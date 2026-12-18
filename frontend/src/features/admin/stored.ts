// Purpose: names the master fields the server does not store. These fields are left out
// of the forms, lists and facts, so a user never types a value that is lost on save. When the server
// stores one of them, remove its key here.
import type { MasterKind } from '@/api/contract';

const NOT_STORED: Partial<Record<MasterKind, string[]>> = {
  banks: ['role', 'usedM'],
  commodities: ['code'],
  ports: ['country'],
  vessels: ['draft', 'coating', 'owner', 'sanctions', 'inClass', 'last3', 'pump', 'loa', 'trades'],
};

/** True when the value of this field survives a save. */
export const isStored = (kind: MasterKind, key: string) => !NOT_STORED[kind]?.includes(key);
