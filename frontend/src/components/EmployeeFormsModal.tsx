import { useState } from "react";
import { useTranslation } from "react-i18next";
import { apiDownload } from "../contexts/api";
import EmployeeSelect from "./EmployeeSelect";

interface Emp {
  id: number; name: string; name_ar?: string; staff_no?: string; civil_id?: string; branch_id: number;
  position?: string; join_date?: string; work_permit_salary?: number; actual_salary?: number;
}
interface Branch { id: number; name: string; name_ar?: string; brand_id?: number | null; }

const COMPANY_KEY = "hr_forms_company";
const COMPANY_FIELDS = ["company", "cr_no", "company_address", "rep_name", "rep_title"] as const;

export default function EmployeeFormsModal({ employees, branches, onClose }: { employees: Emp[]; branches: Branch[]; onClose: () => void }) {
  const { t } = useTranslation();
  const [kind, setKind] = useState<"contract" | "work-start">("contract");
  const [empId, setEmpId] = useState("");
  const [f, setF] = useState<Record<string, string>>(() => ({
    contract_date: new Date().toISOString().slice(0, 10), probation_days: "100", allowances: "", start_type: "first",
  }));
  const companyKey = (e?: Emp) => `${COMPANY_KEY}_${branches.find(b => b.id === e?.branch_id)?.brand_id ?? "none"}`;
  const savedCompany = (e: Emp): Record<string, string> => {
    try {
      const v = JSON.parse(localStorage.getItem(companyKey(e)) || "{}");
      return Object.fromEntries(COMPANY_FIELDS.map(k => [k, typeof v[k] === "string" ? v[k] : ""]));
    } catch { return Object.fromEntries(COMPANY_FIELDS.map(k => [k, ""])); }
  };
  const set = (k: string, v: string) => setF(p => ({ ...p, [k]: v }));

  const pick = (id: string) => {
    setEmpId(id);
    const e = employees.find(x => String(x.id) === id);
    if (!e) return;
    const br = branches.find(b => b.id === e.branch_id);
    setF(p => ({
      ...p,
      ...savedCompany(e),
      nationality: "", qualification: "", address: "", allowances: "",
      position: e.position || "",
      workplace: br ? (br.name_ar || br.name) : "",
      start_date: e.join_date || "",
      basic: String(e.work_permit_salary || e.actual_salary || ""),
      salary: e.actual_salary ? String(e.actual_salary) : "",
    }));
  };

  const download = () => {
    const e = employees.find(x => String(x.id) === empId);
    if (!e) return;
    const keys = kind === "contract"
      ? ["contract_date", ...COMPANY_FIELDS, "nationality", "qualification", "address", "position", "workplace", "start_date", "probation_days", "basic", "allowances"]
      : ["start_date", "nationality", "salary", "position", "start_type"];
    const q = new URLSearchParams();
    keys.forEach(k => { const v = (f[k] ?? "").trim(); if (v !== "" || ["position", "workplace", "start_date"].includes(k)) q.set(k, v); });
    if (kind === "work-start" && f.workplace !== undefined) q.set("branch_name", f.workplace);
    if (kind === "contract") localStorage.setItem(companyKey(e), JSON.stringify(Object.fromEntries(COMPANY_FIELDS.map(k => [k, f[k] || ""]))));
    const label = kind === "contract" ? "عقد عمل" : "مباشرة عمل";
    apiDownload(`/api/hr/employees/${e.id}/forms/${kind}?${q}`, `${label} - ${e.staff_no || e.id}.pdf`);
  };

  const inp = "w-full px-3 py-2 border rounded-lg text-sm";
  const field = (k: string, label: string, type = "text") => (
    <label className="block text-sm">
      <span className="text-gray-600">{t(label)}</span>
      <input type={type} value={f[k] ?? ""} onChange={e => set(k, e.target.value)} className={inp} />
    </label>
  );

  return (
    <div className="fixed inset-0 bg-black/40 flex items-start sm:items-center justify-center z-50 p-4 overflow-y-auto" onClick={onClose}>
      <div className="bg-white rounded-xl shadow-xl w-full max-w-2xl p-5" onClick={e => e.stopPropagation()}>
        <h3 className="text-lg font-bold mb-3">{t("hr_forms")}</h3>
        <div className="flex gap-1 mb-4 bg-gray-100 p-1 rounded-lg w-fit">
          {(["contract", "work-start"] as const).map(k => (
            <button key={k} onClick={() => setKind(k)}
              className={`px-4 py-2 rounded-lg text-sm font-medium ${kind === k ? "bg-white shadow text-emerald-700" : "text-gray-600"}`}>
              {t(k === "contract" ? "form_work_contract" : "form_work_start")}
            </button>
          ))}
        </div>
        <label className="block text-sm mb-3">
          <span className="text-gray-600">{t("employee")}</span>
          <EmployeeSelect employees={employees} value={empId} onChange={pick} />
        </label>
        {empId && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {kind === "contract" ? (<>
              {field("contract_date", "form_contract_date", "date")}
              {field("start_date", "form_start_date", "date")}
              {field("position", "position")}
              {field("workplace", "form_workplace")}
              {field("nationality", "form_nationality")}
              {field("qualification", "form_qualification")}
              {field("address", "form_address")}
              {field("probation_days", "form_probation_days", "number")}
              {field("basic", "form_basic_salary", "number")}
              {field("allowances", "form_allowances", "number")}
              <div className="sm:col-span-2 border-t pt-3 mt-1 text-sm font-semibold text-gray-700">{t("form_first_party")}</div>
              {field("company", "form_company")}
              {field("cr_no", "form_cr_no")}
              {field("company_address", "form_company_address")}
              {field("rep_name", "form_rep_name")}
              {field("rep_title", "form_rep_title")}
            </>) : (<>
              {field("start_date", "form_start_date", "date")}
              {field("workplace", "branch")}
              {field("position", "position")}
              {field("salary", "form_salary", "number")}
              {field("nationality", "form_nationality")}
              <label className="block text-sm">
                <span className="text-gray-600">{t("form_start_type")}</span>
                <select value={f.start_type} onChange={e => set("start_type", e.target.value)} className={inp}>
                  <option value="first">{t("form_start_first")}</option>
                  <option value="after_leave">{t("form_start_after_leave")}</option>
                </select>
              </label>
            </>)}
          </div>
        )}
        <p className="text-xs text-gray-500 mt-3">{t("form_blank_hint")}</p>
        <div className="flex justify-end gap-2 mt-4">
          <button onClick={onClose} className="px-4 py-2 bg-gray-100 rounded-lg text-sm">{t("cancel")}</button>
          <button disabled={!empId} onClick={download} className="px-4 py-2 bg-red-600 text-white rounded-lg text-sm disabled:opacity-50">{t("form_download_pdf")}</button>
        </div>
      </div>
    </div>
  );
}
