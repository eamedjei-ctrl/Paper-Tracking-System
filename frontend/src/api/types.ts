// Shapes of the data the backend sends back. Kept in one place so every page agrees.

export type Role = "owner" | "admin" | "staff" | "viewer";

export interface Tokens {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  tracking_prefix: string;
  logo_url: string | null;
  phone: string | null;
  email: string | null;
  timezone: string | null;
  is_active: boolean;
  trial_ends_at: string | null;
  created_at: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  phone: string | null;
  role: Role;
  department_id: string | null;
  is_active: boolean;
  last_login_at: string | null;
  created_at?: string;
}

/** What GET /auth/me returns: the user plus their organization. */
export interface Me extends User {
  organization: Organization;
}

export type InvitationStatus = "pending" | "accepted" | "revoked" | "expired";

export interface Invitation {
  id: string;
  email: string;
  role: Role;
  status: InvitationStatus;
  department_id: string | null;
  expires_at: string;
  accepted_at: string | null;
  created_at: string;
  invite_url?: string | null; // only filled in while email isn't wired up (dev)
}

/** Every list endpoint returns this shape. */
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
}
