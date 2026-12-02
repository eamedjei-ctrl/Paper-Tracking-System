/*
 * Every page of the website, in one place.
 * Pages are loaded lazily (only when first opened) to keep the first download small.
 */
import { lazy } from "react";
import { createBrowserRouter, Navigate } from "react-router-dom";
import { AdminLayout } from "@/layouts/AdminLayout";
import { AppLayout } from "@/layouts/AppLayout";
import { PublicLayout } from "@/layouts/PublicLayout";
import { GuestOnly, RequireAuth, RequireRole, RequireSuperadmin } from "./guards";
import { NAV } from "./nav";

const LoginPage = lazy(() => import("@/features/auth/LoginPage"));
const SignupPage = lazy(() => import("@/features/auth/SignupPage"));
const ForgotPasswordPage = lazy(() => import("@/features/auth/ForgotPasswordPage"));
const ResetPasswordPage = lazy(() => import("@/features/auth/ResetPasswordPage"));
const AcceptInvitePage = lazy(() => import("@/features/auth/AcceptInvitePage"));
const LandingPage = lazy(() => import("@/features/placeholders/LandingPage"));
const ComingSoonPage = lazy(() => import("@/features/placeholders/ComingSoonPage"));
const NotFoundPage = lazy(() => import("@/features/placeholders/NotFoundPage"));

// Pages not built yet: one placeholder route per menu item, protected by its role.
const appPages = NAV.map((item) => {
  const page = { path: item.to.slice(1), element: <ComingSoonPage title={item.label} description={item.description} phase={item.phase} /> };
  return item.min ? { element: <RequireRole min={item.min} />, children: [page] } : page;
});

export const router = createBrowserRouter([
  {
    element: <PublicLayout />,
    children: [
      { path: "/", element: <LandingPage /> },
      { path: "/forgot-password", element: <ForgotPasswordPage /> },
      { path: "/reset-password", element: <ResetPasswordPage /> },
      { path: "/invite/accept", element: <AcceptInvitePage /> },
      { path: "/accept-invite", element: <AcceptInvitePage /> },
      { path: "/track/:trackingNumber?", element: <ComingSoonPage title="Track a document" description="Public tracking by number or QR code." phase={4} /> },
      {
        element: <GuestOnly />,
        children: [
          { path: "/login", element: <LoginPage /> },
          { path: "/signup", element: <SignupPage /> },
        ],
      },
    ],
  },
  {
    element: <RequireAuth />,
    children: [
      {
        element: <AppLayout />,
        children: [
          ...appPages,
          { path: "documents/:id", element: <ComingSoonPage title="Document" description="Document details, timeline and actions." phase={3} /> },
          { path: "app", element: <Navigate to="/dashboard" replace /> },
        ],
      },
      {
        path: "/admin",
        element: <RequireSuperadmin />,
        children: [
          {
            element: <AdminLayout />,
            children: [{ index: true, element: <ComingSoonPage title="Platform admin" description="Organizations, plans and revenue." phase={7} /> }],
          },
        ],
      },
    ],
  },
  { element: <PublicLayout />, children: [{ path: "*", element: <NotFoundPage /> }] },
]);
