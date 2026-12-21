import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { BrandProvider, useBrand } from "./contexts/BrandContext";
import Layout from "./components/Layout";
import LoginPage from "./pages/LoginPage";
import BrandSelectPage from "./pages/BrandSelectPage";
import DashboardPage from "./pages/DashboardPage";
import PersonnelDashboardPage from "./pages/PersonnelDashboardPage";
import SalesPage from "./pages/SalesPage";
import PurchasesPage from "./pages/PurchasesPage";
import ExpensesPage from "./pages/ExpensesPage";
import HRPage from "./pages/HRPage";
import CashPage from "./pages/CashPage";
import SettingsPage from "./pages/SettingsPage";
import TransfersPage from "./pages/TransfersPage";
import InventoryPage from "./pages/InventoryPage";
import ContractsPage from "./pages/ContractsPage";
import RenewalsPage from "./pages/RenewalsPage";
import PurchaseDashboardPage from "./pages/PurchaseDashboardPage";
import ProcurementPage from "./pages/ProcurementPage";
import AccountingPage from "./pages/AccountingPage";
import { useState, useEffect } from "react";
import "./i18n";

function ProtectedRoutes() {
  const { user } = useAuth();
  const { selectedBrand, isGroupView, brands, selectBrand } = useBrand();
  const [brandChosen, setBrandChosen] = useState(false);

  // Auto-select if only 1 brand
  useEffect(() => {
    if (brands.length === 1 && !selectedBrand && !isGroupView && !brandChosen) {
      selectBrand(brands[0]);
      setBrandChosen(true);
    }
  }, [brands, selectedBrand, isGroupView, brandChosen, selectBrand]);

  if (!user) return <Navigate to="/login" />;

  // If no brand selected and not group view, show brand selector (multi-brand)
  if (!selectedBrand && !isGroupView && !brandChosen && brands.length > 1) {
    return <BrandSelectPage onSelect={() => setBrandChosen(true)} />;
  }

  const isPersonnel = ["personnel", "personnel_manager", "hr_officer"].includes(user?.role || "");
  const isPurchase = ["purchase_officer", "purchase_manager"].includes(user?.role || "");
  const restricted = isPersonnel || isPurchase;
  const isHrOfficer = user?.role === "hr_officer";
  const isBranch = user?.role === "staff" || (!!user?.read_only && !!user?.allowed_tabs && !user.allowed_tabs.includes("dashboard"));
  const branchHome = (() => {
    const tabs = user?.allowed_tabs;
    const order: [string, string][] = [["sales", "/sales"], ["purchases", "/purchases"], ["expenses", "/expenses"], ["hr", "/hr"], ["cash", "/cash"], ["transfers", "/transfers"]];
    const hit = order.find(([k]) => !tabs || tabs.includes(k));
    return hit ? hit[1] : "/sales";
  })();
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={isBranch ? <Navigate to={branchHome} replace /> : isPersonnel ? <PersonnelDashboardPage /> : isPurchase ? <PurchaseDashboardPage /> : <DashboardPage />} />
        <Route path="/sales" element={restricted ? <Navigate to="/" /> : <SalesPage />} />
        <Route path="/purchases" element={restricted && !isHrOfficer ? <Navigate to="/" /> : <PurchasesPage />} />
        <Route path="/procurement" element={(isPersonnel && !isHrOfficer) || user?.role === "staff" ? <Navigate to="/" /> : <ProcurementPage />} />
        <Route path="/expenses" element={isPurchase ? <Navigate to="/" /> : <ExpensesPage />} />
        <Route path="/hr" element={isPurchase ? <Navigate to="/" /> : <HRPage />} />
        <Route path="/renewals" element={isPurchase ? <Navigate to="/" /> : <RenewalsPage />} />
        <Route path="/cash" element={<CashPage />} />
        <Route path="/transfers" element={restricted && !(isHrOfficer && (user?.allowed_tabs || []).includes("transfers")) ? <Navigate to="/" /> : <TransfersPage />} />
        <Route path="/inventory" element={restricted ? <Navigate to="/" /> : <InventoryPage />} />
        <Route path="/contracts" element={restricted ? <Navigate to="/" /> : <ContractsPage />} />
        <Route path="/accounting" element={user?.accounting ? <AccountingPage /> : <Navigate to="/" />} />
        <Route path="/settings" element={restricted ? <Navigate to="/" /> : <SettingsPage />} />
        <Route path="/brands" element={<BrandSelectPage onSelect={() => setBrandChosen(true)} />} />
      </Route>
    </Routes>
  );
}

function AppRoutes() {
  const { user } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" /> : <LoginPage />} />
      <Route path="/*" element={<ProtectedRoutes />} />
    </Routes>
  );
}

// Prevents duplicate submissions from double-clicking any form's save button.
function useGlobalSubmitGuard() {
  useEffect(() => {
    const onSubmit = (e: Event) => {
      const form = e.target;
      if (!(form instanceof HTMLFormElement)) return;
      if (form.dataset.submitting === "1") {
        e.preventDefault();
        e.stopImmediatePropagation();
        return;
      }
      form.dataset.submitting = "1";
      const btns = Array.from(
        form.querySelectorAll('button:not([type="button"]):not([type="reset"])')
      ) as HTMLButtonElement[];
      const justDisabled = btns.filter(b => !b.disabled);
      justDisabled.forEach(b => { b.disabled = true; });
      window.setTimeout(() => {
        form.dataset.submitting = "";
        justDisabled.forEach(b => { b.disabled = false; });
      }, 2500);
    };
    document.addEventListener("submit", onSubmit, true);
    return () => document.removeEventListener("submit", onSubmit, true);
  }, []);
}

export default function App() {
  useGlobalSubmitGuard();
  return (
    <BrowserRouter>
      <AuthProvider>
        <BrandProvider>
          <AppRoutes />
        </BrandProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
