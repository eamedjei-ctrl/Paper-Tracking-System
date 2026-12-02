/*
 * The list of all pages (routes).
 *  - Public pages: anyone can open them.
 *  - Everything inside <ProtectedRoute> needs you to be signed in,
 *    and is drawn inside <Layout> (sidebar + top bar).
 */
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { GuestOnly, ProtectedRoute } from "./components/ProtectedRoute";
import { RoleGate } from "./components/RoleGate";
import { ToastProvider } from "./components/Toast";
import AcceptInvite from "./pages/AcceptInvite";
import Account from "./pages/Account";
import AuditLog from "./pages/AuditLog";
import Departments from "./pages/Departments";
import DocumentDetail from "./pages/DocumentDetail";
import Documents from "./pages/Documents";
import ForgotPassword from "./pages/ForgotPassword";
import Inbox from "./pages/Inbox";
import Invitations from "./pages/Invitations";
import Login from "./pages/Login";
import NotFound from "./pages/NotFound";
import Organization from "./pages/Organization";
import Overview from "./pages/Overview";
import People from "./pages/People";
import ResetPassword from "./pages/ResetPassword";
import Signup from "./pages/Signup";

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            {/* Only for signed-out visitors */}
            <Route element={<GuestOnly />}>
              <Route path="/login" element={<Login />} />
              <Route path="/signup" element={<Signup />} />
            </Route>
            {/* Public: work whether or not you're signed in */}
            <Route path="/forgot-password" element={<ForgotPassword />} />
            <Route path="/reset-password" element={<ResetPassword />} />
            <Route path="/accept-invite" element={<AcceptInvite />} />

            {/* Signed-in pages */}
            <Route element={<ProtectedRoute />}>
              <Route element={<Layout />}>
                <Route path="/" element={<Overview />} />
                <Route path="/documents" element={<Documents />} />
                <Route path="/documents/:id" element={<DocumentDetail />} />
                <Route path="/departments" element={<Departments />} />
                <Route path="/inbox" element={<Inbox />} />
                <Route path="/audit" element={<RoleGate min="admin" redirect><AuditLog /></RoleGate>} />
                <Route path="/users" element={<People />} />
                <Route path="/invitations" element={<RoleGate min="admin" redirect><Invitations /></RoleGate>} />
                <Route path="/organization" element={<Organization />} />
                <Route path="/account" element={<Account />} />
                <Route path="*" element={<NotFound />} />
              </Route>
            </Route>
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
