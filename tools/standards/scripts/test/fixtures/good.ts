/**
 * Module: profiles / profile.service
 * Business rules for member profiles. Payload hooks and custom endpoints call this service;
 * it never touches HTTP objects directly, so the same rules serve REST, GraphQL and jobs.
 * Scope: example fixture (owner-only editing)
 */
import type { Payload } from 'payload';
import { AccessDenied } from '../../shared/errors';
import type { Logger } from '../../shared/logger';
import type { Profile } from './profile.types';

// Fields an owner may change on their own profile; anything else is dropped (mass assignment).
const EDITABLE_FIELDS = ['headline', 'bio', 'city'];

/**
 * Purpose:  Keep only the fields an owner is allowed to edit.
 * Inputs:   changes - field values requested by the client.
 * Output:   a new object holding the allowed fields only.
 * Errors:   none.
 * Security: OWASP A01 - stops a client from setting role, owner or status through the edit form.
 * Scope:    example fixture
 */
export function pickEditable(changes: Record<string, unknown>): Record<string, unknown> {
  // Filter the requested entries against the allow-list.
  const allowed = Object.entries(changes).filter(([field]) => EDITABLE_FIELDS.includes(field));
  // Rebuild a plain object from what is left.
  return Object.fromEntries(allowed);
}

/**
 * Purpose:  Owner-facing operations on a member profile.
 * Scope:    example fixture
 */
export class ProfileService {
  /**
   * Purpose:  Build the service with its collaborators.
   * Inputs:   payload - Payload local API; logger - shared logger.
   * Output:   a ProfileService.
   * Errors:   none.
   * Security: none.
   * Scope:    example fixture
   */
  constructor(private readonly payload: Payload, private readonly logger: Logger) {}

  /**
   * Purpose:  Apply an owner's edit to their own profile.
   * Inputs:   userId - signed-in user; profileId - target profile; changes - requested values.
   * Output:   the updated profile.
   * Errors:   AccessDenied when the user does not own the profile.
   * Security: OWASP A01 - ownership checked on the server for every write; access rules stay on.
   * Scope:    example fixture
   */
  async updateOwnProfile(userId: string, profileId: string, changes: Record<string, unknown>): Promise<Profile> {
    // Load the profile with Payload's access rules applied.
    const profile = await this.payload.findByID({ collection: 'profiles', id: profileId, overrideAccess: false });
    // Refuse anyone who is not the owner.
    this.assertOwner(profile.owner, userId);
    // Write only the allowed fields and return the stored result.
    return this.payload.update({
      collection: 'profiles',
      id: profileId,
      data: pickEditable(changes),
      overrideAccess: false,
    });
  }

  /**
   * Purpose:  Stop the request when the user is not the owner.
   * Inputs:   ownerId - owner stored on the record; userId - signed-in user.
   * Output:   none.
   * Errors:   AccessDenied, after logging the attempt.
   * Security: OWASP A01 and A09 - fails closed and leaves an audit line.
   * Scope:    example fixture
   */
  private assertOwner(ownerId: string, userId: string): void {
    // Owners pass straight through.
    if (ownerId === userId) return;
    // Record who tried what, without personal data beyond the ids.
    this.logger.warn('profile.edit.denied', { ownerId, userId });
    // Stop the request.
    throw new AccessDenied('not the owner of this profile');
  }
}
