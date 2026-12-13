import { Link, Navigate, NavLink, Route, Routes, useNavigate } from "react-router-dom";
import { ROLES, useAuth } from "./auth";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import Verify from "./pages/Verify";
import AdminDashboard from "./pages/admin/AdminDashboard";
import Users from "./pages/admin/Users";
import Devices from "./pages/admin/Devices";
import Samples from "./pages/lab/Samples";
import SampleDetail from "./pages/lab/SampleDetail";
import Reports from "./pages/lab/Reports";
import ReportPage from "./pages/lab/ReportPage";
import MyListings from "./pages/company/MyListings";
import Enquiries from "./pages/company/Enquiries";
import Marketplace from "./pages/buyer/Marketplace";
import ListingDetail from "./pages/buyer/ListingDetail";

// FR-1.3: the menu only shows what the role may use; the API enforces it on every request.
const NAV = {
  [ROLES.ADMIN]: [["/admin", "Dashboard"], ["/admin/users", "Users"], ["/admin/devices", "Devices"]],
  [ROLES.TECH]: [["/samples", "Samples"], ["/reports", "Reports"]],
  [ROLES.MANAGER]: [["/reports?status=Submitted", "Review queue"], ["/samples", "Samples"], ["/reports", "All reports"]],
  [ROLES.COMPANY]: [["/reports", "My reports"], ["/my-listings", "My listings"], ["/enquiries", "Enquiries"]],
  [ROLES.BUYER]: [["/market", "Marketplace"], ["/enquiries", "My enquiries"]],
};
const HOME = {
  [ROLES.ADMIN]: "/admin", [ROLES.TECH]: "/samples", [ROLES.MANAGER]: "/reports?status=Submitted",
  [ROLES.COMPANY]: "/reports", [ROLES.BUYER]: "/market",
};

function Guard({ roles, children }) {
  const { user, loading } = useAuth();
  if (loading) return <p className="muted pad">Loading…</p>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <div className="alert error">Your role cannot use this page.</div>;
  return children;
}

function Header() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  return (
    <header className="topbar">
      <Link to={user ? HOME[user.role] : "/"} className="brand">
        <span className="logo" aria-hidden>◆</span> OreConnect
      </Link>
      <nav className="mainnav">
        {user && NAV[user.role].map(([to, label]) => <NavLink key={to} to={to} end>{label}</NavLink>)}
        <NavLink to="/verify">Verify a report</NavLink>
      </nav>
      <div className="userbox">
        {user ? (
          <>
            <span className="who"><b>{user.full_name}</b><small>{user.role}</small></span>
            <button className="btn ghost sm" onClick={() => { logout(); nav("/login"); }}>Log out</button>
          </>
        ) : (
          <Link className="btn sm" to="/login">Log in</Link>
        )}
      </div>
    </header>
  );
}

export default function App() {
  const { user } = useAuth();
  const { ADMIN, TECH, MANAGER, COMPANY, BUYER } = ROLES;
  return (
    <>
      <Header />
      <main className="container">
        <Routes>
          <Route path="/" element={<Navigate to={user ? HOME[user.role] : "/login"} replace />} />
          <Route path="/login" element={user ? <Navigate to={HOME[user.role]} replace /> : <Login />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/verify" element={<Verify />} />
          <Route path="/verify/:number" element={<Verify />} />

          <Route path="/admin" element={<Guard roles={[ADMIN]}><AdminDashboard /></Guard>} />
          <Route path="/admin/users" element={<Guard roles={[ADMIN]}><Users /></Guard>} />
          <Route path="/admin/devices" element={<Guard roles={[ADMIN]}><Devices /></Guard>} />

          <Route path="/samples" element={<Guard roles={[TECH, MANAGER]}><Samples /></Guard>} />
          <Route path="/samples/:id" element={<Guard roles={[TECH, MANAGER]}><SampleDetail /></Guard>} />
          <Route path="/reports" element={<Guard roles={[TECH, MANAGER, COMPANY]}><Reports /></Guard>} />
          <Route path="/reports/:id" element={<Guard roles={[TECH, MANAGER, COMPANY, BUYER]}><ReportPage /></Guard>} />

          <Route path="/my-listings" element={<Guard roles={[COMPANY]}><MyListings /></Guard>} />
          <Route path="/enquiries" element={<Guard roles={[COMPANY, BUYER]}><Enquiries /></Guard>} />
          <Route path="/market" element={<Guard roles={[BUYER]}><Marketplace /></Guard>} />
          <Route path="/market/:id" element={<Guard roles={[BUYER]}><ListingDetail /></Guard>} />
          <Route path="*" element={<p className="pad">Page not found.</p>} />
        </Routes>
      </main>
      <footer className="footer">
        OreConnect does not replace certified laboratory testing or guarantee mineral purity.
      </footer>
    </>
  );
}
