// Purpose: mock MIS, built only from the system's own data (S6-W01, P-M22): the consolidated view
// (one row per LC line, a trade with no LC line is one row, Q-S6-A02-1), supplier
// statistics, the bank-wise LC distribution, the five measures of BRD section 7 (Q-S6-W05-1), and
// the report schedules (download only, Q-S6-A07-1).
// Rules followed:
//   - only records a user confirmed are shown (Q-S6-M01-1): a trade appears once its TC is confirmed
//     (or its contract, for a trade with no TC); later columns stay empty until their step is approved
//   - quantity and price come from the TC, marked, until the contract is confirmed (Q-S6-F05-1)
//   - LC counts and values count Approved, Given to bank and Issued only (Q-S6-A03-1); the average
//     confirmation cost is a simple average (Q-S6-A03-2)
//   - on time: vessel ETD on or before the last day of the shipment period (Q15)
//   - the date range filter uses the date the TC email was received (Q-S6-F17-1)
//   - funding codes and confirmation costs only for users who may view financing (Q-S6-A06-1)
//   - LC dates in lifecycle order: submitted for approval, approved, given to the bank, issued; each
//     from the LC application (step 5), empty until it reaches that state
import { ApiError } from '@/api/contract';
import type { BankStat, LcStatus, MisData, MisFilters, MisRow, Report, ReportSchedule, Stage, StepNo, SupplierStat } from '@/api/types';
import { dischargedMt, fieldStats, varianceCount, vesselEtd } from './area123';
import { PACK_STATUS } from '@/api/rules/lc';
import { currentVessel, linesOf, valueOf } from './area4';
import { packsOf } from './area5';
import { db, find, log, me } from './state';

const STAGE: Record<StepNo, Stage> = { 1: 'Trade confirmation', 2: 'Contract', 3: 'Vessel', 4: 'Financing', 5: 'LC' };
/** LC statuses counted in LC counts and values (Q-S6-A03-1). */
export const COUNTED: LcStatus[] = ['Approved', 'Given to bank', 'Issued'];

const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
/** Reads '26 Aug 2025', '26 Aug 2025 09:15' or '2025-08-26' as a time in ms; null when it cannot. */
function when(s: string | null | undefined): number | null {
  if (!s) return null;
  // The server's form with a time and an offset, for example 2026-03-04T09:30+05:30.
  if (/^\d{4}-\d{2}-\d{2}T\d/.test(s)) { const n = Date.parse(s); return Number.isNaN(n) ? null : n; }
  const iso = /^(\d{4})-(\d{2})-(\d{2})/.exec(s);
  if (iso) return Date.UTC(+iso[1], +iso[2] - 1, +iso[3]);
  const m = /(\d{1,2}) ([A-Za-z]{3})[a-z]* (\d{4})(?:,? (\d{1,2}):(\d{2}))?/.exec(s);
  if (!m || MONTHS.indexOf(m[2].toLowerCase()) < 0) return null;
  return Date.UTC(+m[3], MONTHS.indexOf(m[2].toLowerCase()), +m[1], +(m[4] ?? 0), +(m[5] ?? 0));
}
/** Last day of the contract shipment period ('01 to 31 Aug 2025', 'Aug 2025', '15 Sep to 15 Oct 2025'). */
function shipmentEnd(s: string): number | null {
  const all = [...s.matchAll(/(?:(\d{1,2})\s+)?([A-Za-z]{3})[a-z]*\.?\s+'?(\d{4})/g)].filter((m) => MONTHS.includes(m[2].toLowerCase()));
  const last = all.at(-1);
  if (!last) return null;
  const mon = MONTHS.indexOf(last[2].toLowerCase()); const year = +last[3];
  const day = last[1] ? +last[1] : new Date(Date.UTC(year, mon + 1, 0)).getUTCDate();
  return Date.UTC(year, mon, day);
}
const trailingDate = (note?: string) => (note ? /(\d{2} \w{3} \d{4})$/.exec(note)?.[1] ?? null : null);

/** The latest audit time for a trade whose text matches, else the date in the step's done note. */
function stepDate(id: string, step: StepNo, re: RegExp): string | null {
  const t = find.trade(id)!;
  if (t.status[step] !== 'done') return null;
  return db.audit.find((a) => a.ref === id && re.test(a.what))?.t ?? trailingDate(t.doneNotes[step]);
}

/** The confirmation rate of a quote in % per year, when the rate is written that way. */
const pctOf = (rate?: string | null) => { const m = /^\s*(\d+(?:\.\d+)?)\s*%/.exec(rate ?? ''); return m ? +m[1] : null; };

/** All rows before filters. */
function allRows(): MisRow[] {
  const rows: MisRow[] = [];
  for (const t of db.trades) {
    const confirmed = t.status[1] === 'done' || (t.status[1] === 'skipped' && t.contractStatus === 'confirmed');
    if (!confirmed) continue;
    const sup = db.suppliers.find((s) => s.id === t.supplier);
    const com = db.commodities.find((c) => c.id === t.commodity);
    const contractOk = t.contractStatus === 'confirmed';
    const vesselOk = t.status[3] === 'done';
    const lines = linesOf(t.id);
    const base: Omit<MisRow, 'bank' | 'allocatedMt' | 'fundingCode' | 'confPct' | 'lcNo' | 'lcAmountUsd' | 'lcStatus'> = {
      tradeId: t.id, tcNo: t.tc, contractNo: contractOk ? t.contractNo ?? null : null,
      supplier: sup?.name ?? t.supplier, supplierInMaster: !!sup, commodity: com?.name ?? t.commodity, commodityMaster: com?.name ?? null,
      qtyMt: t.qty ?? 0, priceUsd: t.price ?? 0, fromTc: !contractOk,
      vessel: vesselOk ? currentVessel(t.id) : null,
      dischargedMt: vesselOk ? dischargedMt(t.id) : null,
      stage: STAGE[t.current],
      dates: {
        tcReceived: t.receivedAt ?? t.received ?? null,
        tcConfirmed: t.status[1] === 'done' ? t.confirmedAt ?? null : null,
        contractConfirmed: stepDate(t.id, 2, /contract approved|approved the contract|approved contract/i),
        vesselApproved: stepDate(t.id, 3, /vessel approved|approved vessel|approved the vessel/i),
        allocationApproved: stepDate(t.id, 4, /financing completed/i),
        lcSubmitted: null, lcPackApproved: null, lcSent: null, lcIssued: null,
      },
    };
    if (!lines.length) {
      rows.push({ ...base, bank: null, allocatedMt: null, fundingCode: null, confPct: null, lcNo: null, lcAmountUsd: null, lcStatus: null });
      continue;
    }
    const packs = packsOf(t.id);
    for (const l of lines) {
      const p = packs.find((x) => x.line === l.id), q = l.quote;
      const given = p?.state === 'given' || p?.state === 'issued', passed = given || p?.state === 'approved';
      rows.push({
        ...base, bank: l.bank, allocatedMt: l.qty, fundingCode: q?.fundingCode ?? null, confPct: pctOf(q?.parts.conf?.rate),
        lcNo: p?.lcNo ?? null, lcAmountUsd: valueOf(l), lcStatus: p ? PACK_STATUS[p.state] : null,
        dates: {
          ...base.dates, allocationApproved: q?.goAhead?.at ?? null,
          lcSubmitted: passed || p?.state === 'submitted' ? p?.submittedAt ?? null : null,
          lcPackApproved: passed ? p?.decidedAt ?? null : null,
          lcSent: given ? l.givenOn : null, lcIssued: p?.issuedOn ?? null,
        },
      });
    }
  }
  return rows;
}

function applyFilters(rows: MisRow[], f: MisFilters): MisRow[] {
  const from = when(f.from); const to = when(f.to);
  return rows.filter((r) => {
    const t = find.trade(r.tradeId)!;
    if (f.trade && r.tradeId !== f.trade) return false;
    if (f.supplier && t.supplier !== f.supplier) return false;
    if (f.commodity && t.commodity !== f.commodity) return false;
    if (f.bank && r.bank !== f.bank) return false;
    if (f.vessel && r.vessel !== f.vessel) return false;
    if (f.stage && r.stage !== f.stage) return false;
    if (f.status && r.lcStatus !== f.status) return false;
    if (from != null || to != null) {
      const d = when(r.dates.tcReceived);
      if (d == null) return false;
      if (from != null && d < from) return false;
      if (to != null && d >= to + 86_400_000) return false;
    }
    return true;
  });
}

const avg = (xs: number[]) => (xs.length ? xs.reduce((s, x) => s + x, 0) / xs.length : null);
const round = (n: number | null, d = 2) => (n == null ? null : Math.round(n * 10 ** d) / 10 ** d);
const counted = (r: MisRow) => !!r.lcStatus && COUNTED.includes(r.lcStatus);

function supplierStats(rows: MisRow[], f: MisFilters): SupplierStat[] {
  const names = new Map<string, string>(); // supplier name -> trade supplier id
  for (const s of db.suppliers) if (!f.supplier || s.id === f.supplier) names.set(s.name, s.id);
  for (const r of rows) if (!names.has(r.supplier)) names.set(r.supplier, r.supplier);
  return [...names.keys()].map((name) => {
    const mine = rows.filter((r) => r.supplier === name);
    const lcs = mine.filter(counted);
    const trades = [...new Set(mine.map((r) => r.tradeId))];
    let onTime = 0; let delayed = 0; let discharged = 0;
    for (const id of trades) {
      const t = find.trade(id)!;
      discharged += mine.find((r) => r.tradeId === id)?.dischargedMt ?? 0;
      const etd = when(vesselEtd(id)); const end = shipmentEnd(t.shipment);
      if (etd == null || end == null) continue;
      if (etd <= end) onTime++; else delayed++;
    }
    const conf = lcs.map((r) => r.confPct).filter((x): x is number => x != null);
    const sup = db.suppliers.find((s) => s.name === name);
    return { supplier: name, supplierId: sup?.id ?? null, supplierInMaster: !!sup, lcCount: lcs.length, totalUsd: lcs.reduce((s, r) => s + (r.lcAmountUsd ?? 0), 0), avgConfPct: round(avg(conf), 3), dischargedMt: discharged, onTime, delayed };
  });
}

function bankStats(rows: MisRow[], f: MisFilters): BankStat[] {
  return db.banks.filter((b) => !f.bank || b.id === f.bank).map((b) => {
    const lcs = rows.filter((r) => r.bank === b.id && counted(r));
    const conf = lcs.map((r) => r.confPct).filter((x): x is number => x != null);
    return { bank: b.id, lcCount: lcs.length, lcValueUsd: lcs.reduce((s, r) => s + (r.lcAmountUsd ?? 0), 0), avgConfPct: round(avg(conf), 3) };
  });
}

function measures(rows: MisRow[]): MisData['measures'] {
  const ids = [...new Set(rows.map((r) => r.tradeId))];
  const hours = ids.flatMap((id) => {
    const t = find.trade(id)!; const a = when(t.receivedAt); const b = when(t.confirmedAt);
    return a != null && b != null && t.status[1] === 'done' ? [(b - a) / 3_600_000] : [];
  });
  const days = ids.flatMap((id) => {
    const mine = rows.filter((r) => r.tradeId === id);
    const v = when(mine[0].dates.vesselApproved);
    const lc = mine.map((r) => when(r.dates.lcPackApproved)).filter((x): x is number => x != null).sort((x, y) => x - y)[0];
    return v != null && lc != null ? [(lc - v) / 86_400_000] : [];
  });
  const sups = new Set(ids.map((id) => find.trade(id)!.supplier));
  const stats = fieldStats().filter((s) => sups.has(s.supplier));
  const extracted = stats.reduce((s, x) => s + x.extracted, 0);
  const edited = stats.reduce((s, x) => s + x.edited, 0);
  const reconciled = ids.filter((id) => find.trade(id)!.status[2] === 'done');
  return {
    tcToConfirmedHours: round(avg(hours), 1),
    vesselToLcApprovedDays: round(avg(days), 1),
    editedSharePct: extracted ? round((edited / extracted) * 100, 1) : null,
    variancesPerTrade: reconciled.length ? round(avg(reconciled.map(varianceCount)), 1) : null,
    unlinkedEmails: db.mails.filter((m) => m.box === 'in' && m.linkState === 'none' && !m.notRelevant).length,
    unlinkedEmailsScope: 'all emails, not only the filtered trades',
  };
}

/** The names the supplier and vessel filters offer, from the trades and the masters. */
function choices(): MisData['choices'] {
  const vessels = [...new Set(allRows().map((r) => r.vessel).filter((v): v is string => !!v))].sort();
  return {
    suppliers: db.suppliers.map((s) => ({ value: s.id, label: s.name, inMaster: true })),
    vessels: vessels.map((v) => ({ value: v, label: v, inMaster: db.vessels.some((x) => x.name === v) })),
  };
}

/** GET /mis with filters. */
export function mis(f: MisFilters): MisData {
  const rows = applyFilters(allRows(), f);
  const data: MisData = { rows, suppliers: supplierStats(rows, f), banks: bankStats(rows, f), measures: measures(rows), choices: choices() };
  if (me().access.financing === 'none') {
    data.rows = rows.map((r) => ({ ...r, fundingCode: null, confPct: null }));
    data.suppliers = data.suppliers.map((s) => ({ ...s, avgConfPct: null }));
    data.banks = data.banks.map((b) => ({ ...b, avgConfPct: null }));
  }
  return data;
}

/** PUT /reports/{id}/schedule. Scheduled files are saved for download only; nothing is emailed (Q-S6-A07-1). */
export function saveSchedule(id: string, s: ReportSchedule | null): Report {
  const r = db.reports.find((x) => x.id === id);
  if (!r) throw new ApiError('Report not found.', 404);
  if (s) {
    if (!['day', 'week', 'month'].includes(s.every)) throw new ApiError('Choose every day, every week or every month.', 400);
    if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(s.at)) throw new ApiError('Enter the time as hours and minutes, for example 08:00.', 400);
  }
  r.schedule = s ? { every: s.every, at: s.at, filters: { ...s.filters } } : null;
  log(s ? `Scheduled ${r.name}: every ${s.every} at ${s.at}` : `Removed the schedule of ${r.name}`, 'MIS');
  return r;
}
