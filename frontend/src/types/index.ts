// Friendly names for the backend's data shapes. They all come from the generated
// src/api/schema.d.ts (made from the backend's openapi.json) — never written by hand.
import type { components } from "@/api/schema";

type Schemas = components["schemas"];

export type Me = Schemas["MeOut"];
export type User = Schemas["UserOut"];
export type Organization = Schemas["OrganizationOut"];
export type Role = Schemas["UserRole"];
export type TokenResponse = Schemas["TokenResponse"];
export type SignupRequest = Schemas["SignupRequest"];
export type LoginRequest = Schemas["LoginRequest"];
export type InvitationAccept = Schemas["InvitationAccept"];

/** Every list endpoint returns this shape. */
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
}

export type Doc = Schemas["DocumentOut"];
export type DocStatus = Schemas["DocumentStatus"];
export type Priority = Schemas["DocumentPriority"];
export type DocumentCreate = Schemas["DocumentCreate"];
export type Department = Schemas["DepartmentOut"];
export type DirectoryEntry = Schemas["DirectoryEntry"];
export type Movement = Schemas["MovementOut"];
export type AuditEntry = Schemas["AuditLogOut"];
export type Attachment = Schemas["AttachmentOut"];
