import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

export interface EmployeeOption { id: number; name: string; name_ar?: string; staff_no?: string; civil_id?: string; }

const norm = (s: string) => (s || "").toLowerCase()
  .replace(/[\u064B-\u0652\u0640]/g, "")
  .replace(/[أإآٱ]/g, "ا").replace(/ة/g, "ه").replace(/[ىی]/g, "ي").replace(/ک/g, "ك")
  .replace(/[٠-٩]/g, d => String(d.charCodeAt(0) - 0x0660))
  .replace(/\s+/g, " ").trim();

interface Props {
  employees: EmployeeOption[];
  value?: string;
  defaultValue?: string | number;
  onChange?: (id: string) => void;
  name?: string;
  required?: boolean;
  placeholder?: string;
  className?: string;
}

export default function EmployeeSelect({ employees, value, defaultValue, onChange, name = "employee_id", required, placeholder, className }: Props) {
  const { t } = useTranslation();
  const [inner, setInner] = useState(defaultValue ? String(defaultValue) : "");
  const sel = value !== undefined ? value : inner;
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);

  const label = (e: EmployeeOption) => {
    const primary = e.name_ar || e.name;
    const other = e.name_ar && e.name && e.name !== e.name_ar ? ` / ${e.name}` : "";
    return `${primary}${other}${e.staff_no ? ` (${e.staff_no})` : ""}`;
  };
  const selected = employees.find(e => String(e.id) === sel);

  const matches = useMemo(() => {
    const words = norm(query).split(" ").filter(Boolean);
    if (!words.length) return employees;
    return employees.filter(e => {
      const hay = norm(`${e.name_ar || ""} ${e.name || ""} ${e.staff_no || ""} ${e.civil_id || ""}`);
      return words.every(w => hay.includes(w));
    });
  }, [employees, query]);

  useEffect(() => {
    inputRef.current?.setCustomValidity(required && !selected ? t("select_employee") : "");
  }, [required, selected, t]);

  useEffect(() => {
    listRef.current?.children[hi]?.scrollIntoView({ block: "nearest" });
  }, [hi]);

  const choose = (e: EmployeeOption) => {
    const id = String(e.id);
    if (value === undefined) setInner(id);
    if (id !== sel) onChange?.(id);
    setOpen(false);
    setQuery("");
  };

  return (
    <div className="relative">
      <input type="hidden" name={name} value={sel} />
      <input
        ref={inputRef}
        type="text"
        autoComplete="off"
        value={open ? query : (selected ? label(selected) : "")}
        placeholder={selected && open ? label(selected) : (placeholder || t("select_employee"))}
        onFocus={() => { setOpen(true); setQuery(""); setHi(0); }}
        onBlur={() => setOpen(false)}
        onChange={e => { setQuery(e.target.value); setOpen(true); setHi(0); }}
        onKeyDown={e => {
          if (e.key === "ArrowDown") { e.preventDefault(); setOpen(true); setHi(h => Math.min(h + 1, matches.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setHi(h => Math.max(h - 1, 0)); }
          else if (e.key === "Enter" && open) { e.preventDefault(); if (matches[hi]) choose(matches[hi]); }
          else if (e.key === "Escape") { setOpen(false); setQuery(""); }
        }}
        className={className || "w-full px-3 py-2 border rounded-lg text-sm"}
      />
      {open && (
        <ul ref={listRef} className="absolute z-30 mt-1 w-full min-w-[20rem] max-h-72 overflow-auto bg-white border rounded-lg shadow-lg text-sm">
          {matches.length === 0 && <li className="px-3 py-2 text-gray-400">{t("no_matching_employee")}</li>}
          {matches.map((e, i) => (
            <li key={e.id}
              onMouseDown={ev => { ev.preventDefault(); choose(e); }}
              onMouseEnter={() => setHi(i)}
              className={`px-3 py-2 cursor-pointer ${i === hi ? "bg-emerald-50 text-emerald-800" : ""} ${String(e.id) === sel ? "font-semibold" : ""}`}>
              {label(e)}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
