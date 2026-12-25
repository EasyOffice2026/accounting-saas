import { Fragment, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { apiDownload, apiFetch, apiGet } from "../contexts/api";
import { useBrand } from "../contexts/BrandContext";

// Inventory and costing: item master, links from supplier/transfer items, Central Kitchen batch recipes
// and production, opening stock, dish cost and expected vs actual usage.
interface Item { id: number; code: string; name: string; name_ar: string; kind: string; category: string; unit: string; is_active: boolean; in_pos: boolean; has_recipe: boolean }
interface Source { source: string; id: number; name: string; name_ar: string; group: string; unit: string; price: number; stock_item_id: number | null; factor: number }
interface Line { stock_item_id: number; quantity: number; unit_cost?: number; cost?: number | null }
interface Recipe { id: number; stock_item_id: number; batch_qty: number; notes: string; lines: Line[] }
interface Production { id: number; branch_id: number; date: string; stock_item_id: number; batches: number; expected_qty: number; output_qty: number; yield_pct: number | null; cost: number | null; unit_cost: number | null; status: string; error: string | null; lines: Line[] }
interface Branch { id: number; name: string; name_ar?: string; brand_id: number; unit_type: string }

const T: Record<string, [string, string]> = {
  title: ["Inventory & Costing", "المخزون والتكلفة"],
  items: ["Item master", "قائمة الأصناف"], links: ["Purchase & transfer items", "أصناف الشراء والتحويل"],
  recipes: ["Batch recipes", "وصفات الدفعات"], production: ["Production", "الإنتاج"], opening: ["Opening stock", "مخزون افتتاحي"],
  dish: ["Dish cost", "تكلفة الأطباق"], usage: ["Expected vs actual", "المتوقع مقابل الفعلي"],
  code: ["Code", "الرمز"], name: ["Name", "الاسم"], name_ar: ["Arabic name", "الاسم بالعربي"], kind: ["Type", "النوع"],
  raw: ["Raw (as bought)", "خام (كما يُشترى)"], semi: ["Semi-processed", "نصف مصنّع"], category: ["Category", "الفئة"],
  food: ["Food", "طعام"], beverage: ["Beverage", "مشروبات"], packaging: ["Packaging", "تغليف"], unit: ["Unit", "الوحدة"],
  add: ["Add", "إضافة"], save: ["Save", "حفظ"], sync: ["Sync to POS", "مزامنة مع نقاط البيع"], in_pos: ["In POS", "في نقاط البيع"],
  active: ["Active", "نشط"], factor: ["Units in one", "الوحدات في الواحد"], none: ["— not stock —", "— ليس مخزون —"],
  supplier_items: ["Supplier items", "أصناف الموردين"], transfer_items: ["Transfer items", "أصناف التحويل"],
  makes: ["One batch makes", "الدفعة الواحدة تنتج"], ingredient: ["Ingredient", "المكوّن"], qty: ["Quantity", "الكمية"],
  add_line: ["Add ingredient", "إضافة مكوّن"], output: ["Item made", "الصنف المنتج"], batches: ["Batches", "عدد الدفعات"],
  made: ["Actually made", "المنتج فعلياً"], expected: ["Expected", "المتوقع"], yield: ["Yield", "المردود"], cost: ["Cost", "التكلفة"],
  unit_cost: ["Unit cost", "تكلفة الوحدة"], status: ["Status", "الحالة"], date: ["Date", "التاريخ"], kitchen: ["Central Kitchen", "المطبخ المركزي"],
  post: ["Post production", "ترحيل الإنتاج"], unit_place: ["Branch / store", "الفرع / المخزن"], value: ["Value", "القيمة"],
  post_opening: ["Post opening stock", "ترحيل المخزون الافتتاحي"], price: ["Price", "السعر"], margin: ["Margin", "الهامش"],
  fc: ["Food cost %", "نسبة تكلفة الطعام"], no_recipe: ["No recipe in POS", "لا توجد وصفة في نقاط البيع"],
  from: ["From", "من"], to: ["To", "إلى"], show: ["Show", "عرض"], sold: ["Sold (recipe)", "مباع (وصفة)"],
  in_prod: ["Used in production", "مستخدم في الإنتاج"], waste: ["Waste", "هدر"], count: ["Count diff.", "فرق الجرد"],
  need_name: ["Enter the item name (English or Arabic)", "أدخل اسم الصنف (بالعربية أو الإنجليزية)"], pos_not_sent: ["Saved, but not sent to the POS yet; press Sync to POS", "تم الحفظ لكن لم يُرسل إلى نقاط البيع بعد؛ اضغط مزامنة مع نقاط البيع"],
  movements: ["Stock movements", "حركة المخزون"], all_units: ["All units", "كل الوحدات"], all_items: ["All items", "كل الأصناف"], all_moves: ["All movements", "كل الحركات"],
  mv_note: ["The same records as POS → Inventory → Movements, read live from the POS. Value = quantity × the cost it moved at.", "نفس سجلات نقاط البيع ← المخزون ← الحركات، تُقرأ مباشرة من نقاط البيع. القيمة = الكمية × التكلفة وقت الحركة."],
  mv_lines: ["Movements", "عدد الحركات"], mv_value_in: ["Value in", "قيمة الوارد"], mv_value_out: ["Value out", "قيمة الصادر"], mv_net: ["Net change", "صافي التغير"],
  mv_receipts: ["Receipts", "الاستلامات"], mv_transfers: ["Transfers", "التحويلات"], mv_kind: ["Movement", "الحركة"], mv_in: ["In", "وارد"], mv_out: ["Out", "صادر"],
  mv_balance: ["Balance", "الرصيد"], mv_value: ["Value", "القيمة"], mv_doc: ["Document", "المستند"], mv_empty: ["No movements in these dates", "لا توجد حركات في هذه الفترة"],
  mv_received: ["Received", "استلام"], mv_transfer_in: ["Transfer in", "تحويل وارد"], mv_transfer_out: ["Transfer out", "تحويل صادر"], mv_produced: ["Produced", "إنتاج"],
  mv_used_in_production: ["Used in production", "استخدام في الإنتاج"], mv_sold: ["Sold", "مبيعات"], mv_waste: ["Waste", "هدر"], mv_count: ["Count", "جرد"],
  mv_adjustment: ["Correction", "تصحيح"], mv_revalued: ["Invoice price", "سعر الفاتورة"],
  cost_brand: ["Costs for", "التكلفة حسب"], cost_hint: ["Average cost in the POS today", "متوسط التكلفة في نقاط البيع اليوم"],
  new_recipe: ["New batch recipe", "وصفة دفعة جديدة"], edit_recipe: ["Edit recipe", "تعديل الوصفة"], clear: ["Clear", "مسح"],
  notes: ["Method / notes", "طريقة التحضير / ملاحظات"], notes_hint: ["e.g. blend 5 min, keep chilled 3 days", "مثال: يخلط 5 دقائق، يحفظ مبرداً 3 أيام"],
  qty_batch: ["Qty per batch", "الكمية للدفعة"], line_cost: ["Line cost", "تكلفة السطر"], remove: ["Remove", "حذف"],
  batch_cost: ["Batch cost", "تكلفة الدفعة"], cost_per: ["Cost per", "التكلفة لكل"], cost_unit: ["Cost per unit", "تكلفة الوحدة"],
  yield_batch: ["Batch yield", "إنتاج الدفعة"], ingredients: ["Ingredients", "المكونات"], per_unit: ["Per 1", "لكل 1"],
  edit: ["Edit", "تعديل"], delete: ["Delete", "حذف"], confirm_delete: ["Delete this recipe?", "حذف هذه الوصفة؟"], search: ["Search", "بحث"],
  missing: ["Semi-processed items without a recipe", "أصناف نصف مصنعة بدون وصفة"], no_recipes: ["No batch recipes yet", "لا توجد وصفات دفعات بعد"],
  no_semi: ["Add semi-processed items in the Item master first.", "أضف الأصناف نصف المصنعة في قائمة الأصناف أولاً."],
  no_cost: ["Some ingredients have no cost yet in the POS (no purchases or opening stock), so the total isn't shown.", "بعض المكونات ليس لها تكلفة بعد في نقاط البيع (لا مشتريات أو مخزون افتتاحي)، لذلك لا يظهر الإجمالي."],
  actual: ["Actual", "الفعلي"], variance: ["Variance", "الفرق"], recipe_hint: ["Dish recipes are edited in the POS (Menu → item → Recipe). Semi-processed items appear there as ingredients.", "وصفات الأطباق تُعدّل في نقاط البيع (القائمة ← الصنف ← الوصفة). الأصناف نصف المصنعة تظهر هناك كمكونات."],
};
const input = "border rounded px-2 py-1 text-sm";
const btn = "px-3 py-1 rounded bg-blue-600 text-white text-sm hover:bg-blue-700 disabled:opacity-50";
const f3 = (n: number | null | undefined) => (n == null ? "—" : n.toFixed(3));
const today = () => new Date().toISOString().slice(0, 10);

async function send(path: string, body: Record<string, string>, method = "POST") {
  const res = await apiFetch(path, { method, body: new URLSearchParams(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || res.statusText);
  return data;
}

export default function InventoryPage() {
  const { i18n } = useTranslation();
  const ar = i18n.language === "ar";
  const t = (k: string) => (T[k] ? T[k][ar ? 1 : 0] : k);
  const { brands } = useBrand();
  const [tab, setTab] = useState("items");
  const [items, setItems] = useState<Item[]>([]);
  const [branches, setBranches] = useState<Branch[]>([]);
  const [msg, setMsg] = useState("");
  const loadItems = () => apiGet("/api/inventory/items").then(setItems);
  useEffect(() => { loadItems(); apiGet("/api/branches/?all_brands=1").then(setBranches); }, []);
  const itemName = (id: number) => { const i = items.find((x) => x.id === id); return i ? `${ar ? i.name_ar || i.name : i.name} (${i.unit})` : "?"; };
  const branchName = (id: number) => { const b = branches.find((x) => x.id === id); return b ? (ar ? b.name_ar || b.name : b.name) : "?"; };
  const run = async (fn: () => Promise<unknown>) => { try { setMsg(""); await fn(); } catch (e) { setMsg((e as Error).message); } };
  const ctx = { t, ar, items, branches, brands, itemName, branchName, run, loadItems };
  const tabs = ["items", "links", "recipes", "production", "opening", "movements", "dish", "usage"];
  return (
    <div className="p-4 md:p-6" dir={ar ? "rtl" : "ltr"}>
      <h1 className="text-2xl font-bold mb-4">{t("title")}</h1>
      <div className="flex flex-wrap gap-2 mb-4">
        {tabs.map((k) => <button key={k} onClick={() => setTab(k)} className={`px-3 py-1.5 rounded text-sm ${tab === k ? "bg-blue-600 text-white" : "bg-white shadow"}`}>{t(k)}</button>)}
      </div>
      {msg && <div className="p-3 rounded mb-3 text-sm bg-red-50 text-red-700">{msg}</div>}
      <div className="bg-white rounded-xl shadow p-4 overflow-x-auto">
        {tab === "items" && <ItemsTab {...ctx} />}
        {tab === "links" && <LinksTab {...ctx} />}
        {tab === "movements" && <MovementsTab {...ctx} />}
        {tab === "recipes" && <RecipesTab {...ctx} />}
        {tab === "production" && <ProductionTab {...ctx} />}
        {tab === "opening" && <OpeningTab {...ctx} />}
        {tab === "dish" && <DishTab {...ctx} />}
        {tab === "usage" && <UsageTab {...ctx} />}
      </div>
    </div>
  );
}

type Ctx = { t: (k: string) => string; ar: boolean; items: Item[]; branches: Branch[]; brands: { id: number; name_en: string; name_ar?: string }[];
  itemName: (id: number) => string; branchName: (id: number) => string; run: (fn: () => Promise<unknown>) => Promise<void>; loadItems: () => Promise<void> };

function ItemsTab({ t, items, run, loadItems }: Ctx) {
  const blank = { code: "", name: "", name_ar: "", kind: "raw", category: "food", unit: "kg" };
  const [f, setF] = useState(blank);
  const [edit, setEdit] = useState<Item | null>(null);
  const field = (o: typeof blank, set: (v: typeof blank) => void) => (
    <>
      <input className={`${input} w-20`} placeholder={t("code")} value={o.code} onChange={(e) => set({ ...o, code: e.target.value })} />
      <input className={input} placeholder={`${t("name")} *`} value={o.name} onChange={(e) => set({ ...o, name: e.target.value })} />
      <input className={input} placeholder={t("name_ar")} dir="rtl" value={o.name_ar} onChange={(e) => set({ ...o, name_ar: e.target.value })} />
      <select className={input} value={o.kind} onChange={(e) => set({ ...o, kind: e.target.value })}>{["raw", "semi"].map((k) => <option key={k} value={k}>{t(k)}</option>)}</select>
      <select className={input} value={o.category} onChange={(e) => set({ ...o, category: e.target.value })}>{["food", "beverage", "packaging"].map((k) => <option key={k} value={k}>{t(k)}</option>)}</select>
      <select className={input} value={o.unit} onChange={(e) => set({ ...o, unit: e.target.value })}>{["g", "kg", "ml", "l", "piece"].map((k) => <option key={k}>{k}</option>)}</select>
    </>
  );
  return (
    <div>
      <div className="flex flex-wrap gap-2 mb-4 items-center">
        {field(f, setF)}
        <button className={btn} onClick={() => run(async () => {
          const name = f.name.trim() || f.name_ar.trim();
          if (!name) throw new Error(t("need_name"));
          const r = await send("/api/inventory/items", { ...f, name, name_ar: f.name_ar.trim() || name });
          setF(blank); await loadItems();
          if (r.pos_error) throw new Error(`${t("pos_not_sent")}: ${r.pos_error}`);
        })}>{t("add")}</button>
        <button className="px-3 py-1 rounded bg-gray-100 text-sm" onClick={() => run(async () => { const r = await send("/api/inventory/items/sync", {}); if (r.error) throw new Error(r.error); await loadItems(); })}>{t("sync")}</button>
      </div>
      <table className="w-full text-sm">
        <thead><tr className="text-gray-500">{["code", "name", "kind", "category", "unit", "in_pos", "active", ""].map((k) => <th key={k} className="text-start p-2">{t(k)}</th>)}</tr></thead>
        <tbody>{items.map((i) => edit?.id === i.id ? (
          <tr key={i.id} className="border-t"><td colSpan={8} className="p-2 flex flex-wrap gap-2">
            {field(edit as unknown as typeof blank, (v) => setEdit({ ...edit, ...v }))}
            <label className="text-sm"><input type="checkbox" checked={edit.is_active} onChange={(e) => setEdit({ ...edit, is_active: e.target.checked })} /> {t("active")}</label>
            <button className={btn} onClick={() => run(async () => { const r = await send(`/api/inventory/items/${i.id}`, { ...edit, code: edit.code, is_active: String(edit.is_active) } as unknown as Record<string, string>, "PUT"); setEdit(null); await loadItems(); if (r.pos_error) throw new Error(r.pos_error); })}>{t("save")}</button>
          </td></tr>
        ) : (
          <tr key={i.id} className="border-t cursor-pointer hover:bg-gray-50" onClick={() => setEdit(i)}>
            <td className="p-2">{i.code}</td><td className="p-2">{i.name}<div className="text-gray-400" dir="rtl">{i.name_ar}</div></td>
            <td className="p-2">{t(i.kind)}</td><td className="p-2">{t(i.category)}</td><td className="p-2">{i.unit}</td>
            <td className="p-2">{i.in_pos ? "✓" : "—"}</td><td className="p-2">{i.is_active ? "✓" : "—"}</td><td />
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

function LinksTab({ t, ar, items, run }: Ctx) {
  const [rows, setRows] = useState<Source[]>([]);
  const [source, setSource] = useState("supplier_item");
  const load = () => apiGet("/api/inventory/sources").then(setRows);
  useEffect(() => { load(); }, []);
  const save = (r: Source, stock_item_id: number | null, factor: number) => run(async () => {
    await send("/api/inventory/sources", { source: r.source, id: String(r.id), stock_item_id: String(stock_item_id || 0), factor: String(factor) }); await load();
  });
  return (
    <div>
      <select className={`${input} mb-3`} value={source} onChange={(e) => setSource(e.target.value)}>
        <option value="supplier_item">{t("supplier_items")}</option><option value="transfer_item">{t("transfer_items")}</option>
      </select>
      <table className="w-full text-sm">
        <thead><tr className="text-gray-500"><th className="text-start p-2">{t("name")}</th><th className="text-start p-2">{t("price")}</th><th className="text-start p-2">{t("items")}</th><th className="text-start p-2">{t("factor")}</th></tr></thead>
        <tbody>{rows.filter((r) => r.source === source).map((r) => {
          const si = items.find((i) => i.id === r.stock_item_id);
          return (
            <tr key={`${r.source}:${r.id}`} className="border-t">
              <td className="p-2">{ar ? r.name_ar || r.name : r.name}<span className="text-gray-400"> {r.unit}{r.group ? ` · ${r.group}` : ""}</span></td>
              <td className="p-2">{f3(r.price)}</td>
              <td className="p-2"><select className={input} value={r.stock_item_id || ""} onChange={(e) => save(r, Number(e.target.value) || null, r.factor)}>
                <option value="">{t("none")}</option>{items.filter((i) => i.is_active).map((i) => <option key={i.id} value={i.id}>{ar ? i.name_ar || i.name : i.name} ({i.unit})</option>)}
              </select></td>
              <td className="p-2"><input className={`${input} w-24`} type="number" min="0.001" step="0.001" defaultValue={r.factor} key={`${r.id}:${r.factor}`} disabled={!si}
                onBlur={(e) => { const v = Number(e.target.value); if (v > 0 && v !== r.factor) save(r, r.stock_item_id, v); }} /> {si?.unit}</td>
            </tr>
          );
        })}</tbody>
      </table>
    </div>
  );
}

function LinesEditor({ t, items, lines, setLines, withCost }: Ctx & { lines: Line[]; setLines: (l: Line[]) => void; withCost?: boolean }) {
  return (
    <div className="space-y-2">
      {lines.map((ln, n) => (
        <div key={n} className="flex gap-2 items-center">
          <select className={input} value={ln.stock_item_id || ""} onChange={(e) => setLines(lines.map((x, i) => (i === n ? { ...x, stock_item_id: Number(e.target.value) } : x)))}>
            <option value="">{t("ingredient")}</option>{items.filter((i) => i.is_active).map((i) => <option key={i.id} value={i.id}>{i.name} ({i.unit})</option>)}
          </select>
          <input className={`${input} w-28`} type="number" step="0.001" placeholder={t("qty")} value={ln.quantity || ""} onChange={(e) => setLines(lines.map((x, i) => (i === n ? { ...x, quantity: Number(e.target.value) } : x)))} />
          {withCost && <input className={`${input} w-28`} type="number" step="0.001" placeholder={t("unit_cost")} value={ln.unit_cost || ""} onChange={(e) => setLines(lines.map((x, i) => (i === n ? { ...x, unit_cost: Number(e.target.value) } : x)))} />}
          <button className="text-red-600" onClick={() => setLines(lines.filter((_, i) => i !== n))}>×</button>
        </div>
      ))}
      <button className="text-blue-600 text-sm" onClick={() => setLines([...lines, { stock_item_id: 0, quantity: 0 }])}>+ {t("add_line")}</button>
    </div>
  );
}

function RecipesTab(ctx: Ctx) {
  const { t, ar, items, brands, run } = ctx;
  const blank = { stock_item_id: 0, batch_qty: 0, notes: "", lines: [] as Line[] };
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  const [f, setF] = useState(blank);
  const [picked, setBrand] = useState(0);
  const [costs, setCosts] = useState<Record<number, number>>({});
  const [open, setOpen] = useState<number | null>(null);
  const [q, setQ] = useState("");
  const brand = picked || brands[0]?.id || 0;
  const load = () => apiGet("/api/inventory/recipes").then(setRecipes);
  useEffect(() => { load(); }, []);
  useEffect(() => { if (brand) apiGet(`/api/inventory/item-costs?brand_id=${brand}`).then(setCosts).catch(() => setCosts({})); }, [brand]);
  const item = (id: number) => items.find((i) => i.id === id);
  const nm = (id: number) => { const i = item(id); return i ? (ar ? i.name_ar || i.name : i.name) : "?"; };
  const uc = (id: number) => costs[id] ?? null;
  const lineCost = (l: Line) => (uc(l.stock_item_id) == null ? null : l.quantity * (uc(l.stock_item_id) as number));
  const total = (lines: Line[]) => { const c = lines.map(lineCost); return c.some((x) => x == null) ? null : c.reduce<number>((a, b) => a + (b as number), 0); };
  const semi = items.filter((i) => i.kind === "semi");
  const missing = semi.filter((i) => !recipes.some((r) => r.stock_item_id === i.id));
  const editing = recipes.find((r) => r.stock_item_id === f.stock_item_id);
  const valid = f.lines.filter((l) => l.stock_item_id && l.quantity > 0);
  const fTotal = total(valid);
  const outUnit = item(f.stock_item_id)?.unit || "";
  const th = "text-start p-2 font-medium";
  const shown = recipes.filter((r) => !q || nm(r.stock_item_id).toLowerCase().includes(q.toLowerCase()) || (item(r.stock_item_id)?.code || "").toLowerCase().includes(q.toLowerCase()));
  const edit = (r: Recipe) => { setF({ stock_item_id: r.stock_item_id, batch_qty: r.batch_qty, notes: r.notes || "", lines: r.lines.map((l) => ({ ...l })) }); window.scrollTo({ top: 0, behavior: "smooth" }); };
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <span className="text-gray-500">{t("cost_brand")}</span><BrandPick ar={ar} brands={brands} value={brand} set={setBrand} />
        <span className="text-gray-400">{t("cost_hint")}</span>
      </div>

      <section className="border rounded-lg">
        <div className="flex items-center justify-between px-4 py-3 border-b bg-gray-50 rounded-t-lg">
          <h2 className="font-semibold">{editing ? `${t("edit_recipe")}: ${nm(f.stock_item_id)}` : t("new_recipe")}</h2>
          {(f.stock_item_id || f.lines.length > 0) && <button className="text-sm text-gray-600 hover:underline" onClick={() => setF(blank)}>{t("clear")}</button>}
        </div>
        <div className="p-4 space-y-4">
          <div className="grid sm:grid-cols-3 gap-3">
            <label className="text-sm space-y-1"><div className="text-gray-500">{t("output")}</div>
              <select className={`${input} w-full`} value={f.stock_item_id || ""} onChange={(e) => {
                const id = Number(e.target.value); const r = recipes.find((x) => x.stock_item_id === id);
                setF(r ? { stock_item_id: id, batch_qty: r.batch_qty, notes: r.notes || "", lines: r.lines.map((l) => ({ ...l })) } : { ...f, stock_item_id: id });
              }}>
                <option value="">—</option>{semi.map((i) => <option key={i.id} value={i.id}>{i.code ? `${i.code} · ` : ""}{ar ? i.name_ar || i.name : i.name} ({i.unit}){i.has_recipe ? " ✓" : ""}</option>)}
              </select>
            </label>
            <label className="text-sm space-y-1"><div className="text-gray-500">{t("makes")}</div>
              <div className="flex items-center gap-2"><input className={`${input} w-full`} type="number" step="0.001" min="0" value={f.batch_qty || ""} onChange={(e) => setF({ ...f, batch_qty: Number(e.target.value) })} /><span className="text-gray-500">{outUnit}</span></div>
            </label>
            <label className="text-sm space-y-1"><div className="text-gray-500">{t("notes")}</div>
              <input className={`${input} w-full`} value={f.notes} placeholder={t("notes_hint")} onChange={(e) => setF({ ...f, notes: e.target.value })} />
            </label>
          </div>
          {semi.length === 0 && <div className="text-sm text-amber-700 bg-amber-50 rounded p-2">{t("no_semi")}</div>}
          <table className="w-full text-sm">
            <thead><tr className="text-gray-500 border-b"><th className={`${th} w-8`}>#</th><th className={th}>{t("ingredient")}</th><th className={th}>{t("unit")}</th>
              <th className={`${th} text-end`}>{t("qty_batch")}</th><th className={`${th} text-end`}>{t("unit_cost")}</th><th className={`${th} text-end`}>{t("line_cost")}</th><th className={`${th} text-end`}>%</th><th className="w-8" /></tr></thead>
            <tbody>{f.lines.map((ln, n) => {
              const lc = ln.stock_item_id && ln.quantity ? lineCost(ln) : null;
              return (
                <tr key={n} className="border-b">
                  <td className="p-2 text-gray-400">{n + 1}</td>
                  <td className="p-2"><select className={`${input} w-full`} value={ln.stock_item_id || ""} onChange={(e) => setF({ ...f, lines: f.lines.map((x, i) => (i === n ? { ...x, stock_item_id: Number(e.target.value) } : x)) })}>
                    <option value="">{t("ingredient")}</option>{items.filter((i) => i.is_active && i.id !== f.stock_item_id).map((i) => <option key={i.id} value={i.id}>{i.code ? `${i.code} · ` : ""}{ar ? i.name_ar || i.name : i.name}</option>)}
                  </select></td>
                  <td className="p-2 text-gray-500">{item(ln.stock_item_id)?.unit || ""}</td>
                  <td className="p-2 text-end"><input className={`${input} w-28 text-end`} type="number" step="0.001" min="0" value={ln.quantity || ""} onChange={(e) => setF({ ...f, lines: f.lines.map((x, i) => (i === n ? { ...x, quantity: Number(e.target.value) } : x)) })} /></td>
                  <td className="p-2 text-end tabular-nums">{ln.stock_item_id ? f3(uc(ln.stock_item_id)) : ""}</td>
                  <td className="p-2 text-end tabular-nums">{f3(lc)}</td>
                  <td className="p-2 text-end tabular-nums text-gray-500">{lc != null && fTotal ? `${((lc / fTotal) * 100).toFixed(1)}%` : ""}</td>
                  <td className="p-2 text-end"><button className="text-red-600" title={t("remove")} onClick={() => setF({ ...f, lines: f.lines.filter((_, i) => i !== n) })}>×</button></td>
                </tr>
              );
            })}</tbody>
            <tfoot>
              <tr><td colSpan={8} className="p-2"><button className="text-blue-600 text-sm" onClick={() => setF({ ...f, lines: [...f.lines, { stock_item_id: 0, quantity: 0 }] })}>+ {t("add_line")}</button></td></tr>
              <tr className="font-semibold border-t"><td colSpan={5} className="p-2 text-end">{t("batch_cost")}</td><td className="p-2 text-end tabular-nums">{valid.length ? f3(fTotal) : "—"}</td><td colSpan={2} /></tr>
              <tr className="font-semibold"><td colSpan={5} className="p-2 text-end">{t("cost_per")} {outUnit}</td><td className="p-2 text-end tabular-nums">{fTotal != null && f.batch_qty ? f3(fTotal / f.batch_qty) : "—"}</td><td colSpan={2} /></tr>
            </tfoot>
          </table>
          {valid.some((l) => uc(l.stock_item_id) == null) && <div className="text-xs text-amber-700">{t("no_cost")}</div>}
          <div className="flex gap-2">
            <button className={btn} disabled={!f.stock_item_id || !f.batch_qty || !valid.length} onClick={() => run(async () => {
              await send("/api/inventory/recipes", { stock_item_id: String(f.stock_item_id), batch_qty: String(f.batch_qty), notes: f.notes, lines: JSON.stringify(valid) });
              await load(); await ctx.loadItems(); setF(blank);
            })}>{t("save")}</button>
          </div>
        </div>
      </section>

      <section className="border rounded-lg">
        <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 border-b bg-gray-50 rounded-t-lg">
          <h2 className="font-semibold">{t("recipes")} <span className="text-gray-400 font-normal">({recipes.length})</span></h2>
          <input className={input} placeholder={t("search")} value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        {missing.length > 0 && <div className="mx-4 mt-3 text-sm text-amber-800 bg-amber-50 rounded p-2">{t("missing")}: {missing.map((i) => ar ? i.name_ar || i.name : i.name).join("، ")}</div>}
        <table className="w-full text-sm">
          <thead><tr className="text-gray-500 border-b">
            <th className={th}>{t("code")}</th><th className={th}>{t("output")}</th><th className={`${th} text-end`}>{t("yield_batch")}</th><th className={`${th} text-end`}>{t("ingredients")}</th>
            <th className={`${th} text-end`}>{t("batch_cost")}</th><th className={`${th} text-end`}>{t("cost_unit")}</th><th className={th}>{t("notes")}</th><th className={th} />
          </tr></thead>
          <tbody>{shown.map((r) => {
            const it = item(r.stock_item_id); const tot = total(r.lines);
            return (
              <Fragment key={r.id}>
                <tr className="border-b hover:bg-gray-50 cursor-pointer" onClick={() => setOpen(open === r.id ? null : r.id)}>
                  <td className="p-2 text-gray-500">{it?.code || "—"}</td>
                  <td className="p-2 font-medium">{open === r.id ? "▾" : "▸"} {nm(r.stock_item_id)}</td>
                  <td className="p-2 text-end tabular-nums">{f3(r.batch_qty)} {it?.unit}</td>
                  <td className="p-2 text-end">{r.lines.length}</td>
                  <td className="p-2 text-end tabular-nums">{f3(tot)}</td>
                  <td className="p-2 text-end tabular-nums">{tot != null ? `${f3(tot / r.batch_qty)} / ${it?.unit}` : "—"}</td>
                  <td className="p-2 text-gray-500 max-w-xs truncate">{r.notes}</td>
                  <td className="p-2 text-end whitespace-nowrap" onClick={(e) => e.stopPropagation()}>
                    <button className="text-blue-600 hover:underline me-3" onClick={() => edit(r)}>{t("edit")}</button>
                    <button className="text-red-600 hover:underline" onClick={() => { if (confirm(t("confirm_delete"))) run(async () => { await send(`/api/inventory/recipes/${r.id}`, {}, "DELETE"); await load(); await ctx.loadItems(); }); }}>{t("delete")}</button>
                  </td>
                </tr>
                {open === r.id && (
                  <tr className="border-b bg-gray-50"><td colSpan={8} className="p-3">
                    <table className="w-full text-xs">
                      <thead><tr className="text-gray-500"><th className={th}>{t("ingredient")}</th><th className={`${th} text-end`}>{t("qty_batch")}</th><th className={`${th} text-end`}>{t("per_unit")} {it?.unit}</th><th className={`${th} text-end`}>{t("unit_cost")}</th><th className={`${th} text-end`}>{t("line_cost")}</th><th className={`${th} text-end`}>%</th></tr></thead>
                      <tbody>{r.lines.map((l, n) => { const lc = lineCost(l); return (
                        <tr key={n} className="border-t">
                          <td className="p-2">{nm(l.stock_item_id)}</td>
                          <td className="p-2 text-end tabular-nums">{f3(l.quantity)} {item(l.stock_item_id)?.unit}</td>
                          <td className="p-2 text-end tabular-nums">{f3(l.quantity / r.batch_qty)} {item(l.stock_item_id)?.unit}</td>
                          <td className="p-2 text-end tabular-nums">{f3(uc(l.stock_item_id))}</td>
                          <td className="p-2 text-end tabular-nums">{f3(lc)}</td>
                          <td className="p-2 text-end tabular-nums">{lc != null && tot ? `${((lc / tot) * 100).toFixed(1)}%` : "—"}</td>
                        </tr>); })}</tbody>
                    </table>
                  </td></tr>
                )}
              </Fragment>
            );
          })}
          {shown.length === 0 && <tr><td colSpan={8} className="p-6 text-center text-gray-400">{t("no_recipes")}</td></tr>}
          </tbody>
        </table>
      </section>
    </div>
  );
}

function ProductionTab(ctx: Ctx) {
  const { t, branches, itemName, branchName, run } = ctx;
  const kitchens = branches.filter((b) => b.unit_type === "central_kitchen");
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  const [rows, setRows] = useState<Production[]>([]);
  const [f, setF] = useState({ branch_id: 0, date: today(), recipe_id: 0, batches: 1, output_qty: 0 });
  const load = () => apiGet("/api/inventory/production").then(setRows);
  useEffect(() => { apiGet("/api/inventory/recipes").then(setRecipes); load(); }, []);
  const branchId = f.branch_id || kitchens[0]?.id || 0;
  const recipe = recipes.find((r) => r.id === f.recipe_id);
  return (
    <div>
      <div className="flex flex-wrap gap-2 items-center mb-4">
        <select className={input} value={branchId} onChange={(e) => setF({ ...f, branch_id: Number(e.target.value) })}>{kitchens.map((b) => <option key={b.id} value={b.id}>{branchName(b.id)}</option>)}</select>
        <input className={input} type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} />
        <select className={input} value={f.recipe_id || ""} onChange={(e) => { const r = recipes.find((x) => x.id === Number(e.target.value)); setF({ ...f, recipe_id: Number(e.target.value), output_qty: r ? r.batch_qty * f.batches : 0 }); }}>
          <option value="">{t("output")}</option>{recipes.map((r) => <option key={r.id} value={r.id}>{itemName(r.stock_item_id)}</option>)}
        </select>
        <label className="text-sm">{t("batches")} <input className={`${input} w-20`} type="number" step="0.001" value={f.batches} onChange={(e) => setF({ ...f, batches: Number(e.target.value), output_qty: recipe ? recipe.batch_qty * Number(e.target.value) : f.output_qty })} /></label>
        <label className="text-sm">{t("made")} <input className={`${input} w-24`} type="number" step="0.001" value={f.output_qty || ""} onChange={(e) => setF({ ...f, output_qty: Number(e.target.value) })} /></label>
        <button className={btn} disabled={!f.recipe_id || !f.output_qty || !branchId} onClick={() => run(async () => {
          await send("/api/inventory/production", Object.fromEntries(Object.entries({ ...f, branch_id: branchId }).map(([k, v]) => [k, String(v)]))); await load();
          setTimeout(load, 3000);
        })}>{t("post")}</button>
      </div>
      {recipe && <div className="text-sm text-gray-600 mb-4">{recipe.lines.map((l) => `${itemName(l.stock_item_id)}: ${(l.quantity * f.batches).toFixed(3)}`).join(" · ")}</div>}
      <table className="w-full text-sm">
        <thead><tr className="text-gray-500">{["date", "output", "batches", "expected", "made", "yield", "cost", "unit_cost", "status"].map((k) => <th key={k} className="text-start p-2">{t(k)}</th>)}</tr></thead>
        <tbody>{rows.map((o) => (
          <tr key={o.id} className="border-t">
            <td className="p-2">{o.date}</td><td className="p-2">{itemName(o.stock_item_id)}</td><td className="p-2">{o.batches}</td>
            <td className="p-2">{f3(o.expected_qty)}</td><td className="p-2">{f3(o.output_qty)}</td><td className="p-2">{o.yield_pct == null ? "—" : `${o.yield_pct}%`}</td>
            <td className="p-2">{f3(o.cost)}</td><td className="p-2">{f3(o.unit_cost)}</td><td className="p-2" title={o.error || ""}>{o.status}</td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

function OpeningTab(ctx: Ctx) {
  const { t, branches, branchName, run } = ctx;
  const units = branches.filter((b) => ["sales", "central_store", "central_kitchen"].includes(b.unit_type));
  const [rows, setRows] = useState<{ id: number; branch_id: number; date: string; value: number }[]>([]);
  const [f, setF] = useState<{ branch_id: number; date: string; lines: Line[] }>({ branch_id: 0, date: today(), lines: [] });
  const load = () => apiGet("/api/inventory/opening").then(setRows);
  useEffect(() => { load(); }, []);
  return (
    <div className="grid md:grid-cols-2 gap-6">
      <div className="space-y-3">
        <div className="flex gap-2">
          <select className={input} value={f.branch_id || ""} onChange={(e) => setF({ ...f, branch_id: Number(e.target.value) })}><option value="">{t("unit_place")}</option>{units.map((b) => <option key={b.id} value={b.id}>{branchName(b.id)}</option>)}</select>
          <input className={input} type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} />
        </div>
        <LinesEditor {...ctx} withCost lines={f.lines} setLines={(lines) => setF({ ...f, lines })} />
        <div className="text-sm">{t("value")}: {f3(f.lines.reduce((s, l) => s + l.quantity * (l.unit_cost || 0), 0))}</div>
        <button className={btn} disabled={!f.branch_id || !f.lines.length} onClick={() => run(async () => {
          await send("/api/inventory/opening", { branch_id: String(f.branch_id), date: f.date, lines: JSON.stringify(f.lines.filter((l) => l.stock_item_id && l.quantity > 0)) });
          setF({ ...f, lines: [] }); await load();
        })}>{t("post_opening")}</button>
      </div>
      <table className="w-full text-sm h-fit"><tbody>{rows.map((r) => <tr key={r.id} className="border-t"><td className="p-2">{r.date}</td><td className="p-2">{branchName(r.branch_id)}</td><td className="p-2">{f3(r.value)}</td></tr>)}</tbody></table>
    </div>
  );
}

function BrandPick({ ar, brands, value, set }: { ar: boolean; brands: Ctx["brands"]; value: number; set: (n: number) => void }) {
  return <select className={input} value={value} onChange={(e) => set(Number(e.target.value))}>{brands.map((b) => <option key={b.id} value={b.id}>{ar ? b.name_ar || b.name_en : b.name_en}</option>)}</select>;
}

function DishTab({ t, ar, brands, run }: Ctx) {
  const [picked, setBrand] = useState(0);
  const brand = picked || brands[0]?.id || 0;
  const [rows, setRows] = useState<{ id: string; name: { en: string; ar: string }; category: { en: string; ar: string }; price: number; cost: number | null; margin: number | null; food_cost_pct: number | null; has_recipe: boolean; lines: { name: string; name_ar: string; unit: string; quantity: number; cost: number; line_cost: number }[] }[]>([]);
  const [open, setOpen] = useState("");
  useEffect(() => { if (brand) run(async () => { const r = await apiFetch(`/api/inventory/dish-costs?brand_id=${brand}`); const d = await r.json(); if (!r.ok) throw new Error(d.detail); setRows(d.rows); }); }, [brand]); // eslint-disable-line react-hooks/exhaustive-deps
  const loc = (x: { en: string; ar: string }) => (ar ? x.ar || x.en : x.en);
  return (
    <div>
      <div className="mb-2"><BrandPick ar={ar} brands={brands} value={brand} set={setBrand} /></div>
      <p className="text-sm text-gray-500 mb-3">{t("recipe_hint")}</p>
      <table className="w-full text-sm">
        <thead><tr className="text-gray-500">{["name", "category", "price", "cost", "margin", "fc"].map((k) => <th key={k} className="text-start p-2">{t(k)}</th>)}</tr></thead>
        <tbody>{rows.map((r) => (<Fragment key={r.id}>
          <tr className="border-t cursor-pointer hover:bg-gray-50" onClick={() => setOpen(open === r.id ? "" : r.id)}>
            <td className="p-2">{loc(r.name)}</td><td className="p-2">{loc(r.category)}</td><td className="p-2">{f3(r.price)}</td>
            <td className="p-2">{r.has_recipe && r.cost != null ? f3(r.cost) : <span className="text-amber-600">{t("no_recipe")}</span>}</td>
            <td className="p-2">{r.margin == null ? "—" : f3(r.margin)}</td><td className={`p-2 ${(r.food_cost_pct || 0) > 35 ? "text-red-600" : ""}`}>{r.has_recipe && r.food_cost_pct != null ? `${r.food_cost_pct}%` : "—"}</td>
          </tr>
          {open === r.id && r.lines.map((l, n) => <tr key={`${r.id}:${n}`} className="text-gray-600 bg-gray-50"><td className="p-1 ps-6" colSpan={2}>{ar ? l.name_ar || l.name : l.name}</td><td className="p-1">{l.quantity} {l.unit}</td><td className="p-1">× {f3(l.cost)}</td><td className="p-1">{f3(l.line_cost)}</td><td /></tr>)}
        </Fragment>))}</tbody>
      </table>
    </div>
  );
}

interface Move { id: string; date: string; at: string; branch_id: number; branch: string; branch_ar: string; stock_item_id: number | null; code: string; name: string; name_ar: string; unit: string; kind: string; kind_en: string; kind_ar: string; qty_in: number; qty_out: number; balance: number; unit_cost: number; value: number; document: string; by: string }
const KIND_STYLE: Record<string, string> = { received: "bg-green-100 text-green-800", transfer_in: "bg-teal-100 text-teal-800", produced: "bg-teal-100 text-teal-800", transfer_out: "bg-blue-100 text-blue-800", used_in_production: "bg-indigo-100 text-indigo-800", sold: "bg-gray-100 text-gray-800", waste: "bg-red-100 text-red-800", count: "bg-amber-100 text-amber-800", adjustment: "bg-amber-100 text-amber-800", revalued: "bg-purple-100 text-purple-800" };

function MovementsTab({ t, ar, items, branches, brands, branchName, run }: Ctx) {
  const [picked, setBrand] = useState(0);
  const brand = picked || brands[0]?.id || 0;
  const first = useMemo(() => today().slice(0, 8) + "01", []);
  const [f, setF] = useState({ d1: first, d2: today(), branch_id: 0, stock_item_id: 0, kind: "" });
  const [d, setD] = useState<{ rows: Move[]; value_in: number; value_out: number; net: number } | null>(null);
  const units = branches.filter((b) => b.brand_id === brand && ["sales", "central_store", "central_kitchen"].includes(b.unit_type));
  const q = () => new URLSearchParams(Object.fromEntries(Object.entries({ date_from: f.d1, date_to: f.d2, brand_id: brand, branch_id: f.branch_id, stock_item_id: f.stock_item_id, kind: f.kind, lang: ar ? "ar" : "en" }).filter(([, v]) => v).map(([k, v]) => [k, String(v)]))).toString();
  const show = () => run(async () => { const r = await apiFetch(`/api/inventory/movements?${q()}`); const j = await r.json(); if (!r.ok) throw new Error(j.detail); setD(j); });
  useEffect(() => { if (brand) show(); }, [brand]); // eslint-disable-line react-hooks/exhaustive-deps
  const kinds = ["received", "transfer_in", "transfer_out", "produced", "used_in_production", "sold", "waste", "count", "adjustment", "revalued"];
  const th = "text-start p-2 font-medium whitespace-nowrap";
  const num = "p-2 text-end tabular-nums whitespace-nowrap";
  const count = (k: string[]) => d?.rows.filter((r) => k.includes(r.kind)).length || 0;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2 items-end text-sm">
        <BrandPick ar={ar} brands={brands} value={brand} set={(n) => { setBrand(n); setF({ ...f, branch_id: 0 }); }} />
        <label>{t("from")} <input className={input} type="date" value={f.d1} onChange={(e) => setF({ ...f, d1: e.target.value })} /></label>
        <label>{t("to")} <input className={input} type="date" value={f.d2} onChange={(e) => setF({ ...f, d2: e.target.value })} /></label>
        <select className={input} value={f.branch_id || ""} onChange={(e) => setF({ ...f, branch_id: Number(e.target.value) })}>
          <option value="">{t("all_units")}</option>{units.map((b) => <option key={b.id} value={b.id}>{branchName(b.id)}</option>)}
        </select>
        <select className={input} value={f.stock_item_id || ""} onChange={(e) => setF({ ...f, stock_item_id: Number(e.target.value) })}>
          <option value="">{t("all_items")}</option>{items.map((i) => <option key={i.id} value={i.id}>{i.code ? `${i.code} · ` : ""}{ar ? i.name_ar || i.name : i.name}</option>)}
        </select>
        <select className={input} value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>
          <option value="">{t("all_moves")}</option>{kinds.map((k) => <option key={k} value={k}>{t(`mv_${k}`)}</option>)}
        </select>
        <button className={btn} disabled={!brand} onClick={show}>{t("show")}</button>
        <div className="ms-auto flex gap-2">
          <button className="px-3 py-1.5 rounded border" disabled={!d} onClick={() => run(() => apiDownload(`/api/inventory/movements/export/excel?${q()}`, `Stock_Movements_${f.d1}_${f.d2}.xlsx`))}>{ar ? "إكسل" : "Excel"}</button>
          <button className="px-3 py-1.5 rounded border" disabled={!d} onClick={() => run(() => apiDownload(`/api/inventory/movements/export/pdf?${q()}`, `Stock_Movements_${f.d1}_${f.d2}.pdf`))}>PDF</button>
        </div>
      </div>
      <p className="text-xs text-gray-500">{t("mv_note")}</p>
      {d && (
        <div className="grid grid-cols-2 md:grid-cols-6 gap-3 text-sm">
          {[["mv_lines", String(d.rows.length)], ["mv_value_in", f3(d.value_in)], ["mv_value_out", f3(d.value_out)], ["mv_net", f3(d.net)],
            ["mv_receipts", String(count(["received"]))], ["mv_transfers", String(count(["transfer_in", "transfer_out"]))]].map(([k, v]) => (
            <div key={k} className="border rounded-lg p-3"><div className="text-gray-500 text-xs">{t(k)}</div><div className="text-lg font-semibold tabular-nums">{v}</div></div>
          ))}
        </div>
      )}
      <table className="w-full text-sm">
        <thead><tr className="text-gray-500 border-b">
          <th className={th}>{t("date")}</th><th className={th}>{t("unit_place")}</th><th className={th}>{t("code")}</th><th className={th}>{t("ingredient")}</th><th className={th}>{t("mv_kind")}</th>
          <th className={`${th} text-end`}>{t("mv_in")}</th><th className={`${th} text-end`}>{t("mv_out")}</th><th className={`${th} text-end`}>{t("mv_balance")}</th>
          <th className={`${th} text-end`}>{t("unit_cost")}</th><th className={`${th} text-end`}>{t("mv_value")}</th><th className={th}>{t("mv_doc")}</th>
        </tr></thead>
        <tbody>{d?.rows.map((r) => (
          <tr key={r.id} className="border-b hover:bg-gray-50">
            <td className="p-2 whitespace-nowrap">{r.date}<div className="text-xs text-gray-400">{new Date(r.at).toLocaleTimeString(ar ? "ar-KW" : "en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kuwait" })}</div></td>
            <td className="p-2">{ar ? r.branch_ar : r.branch}</td>
            <td className="p-2 text-gray-500">{r.code || "—"}</td>
            <td className="p-2">{ar ? r.name_ar || r.name : r.name} <span className="text-gray-400">{r.unit}</span></td>
            <td className="p-2"><span className={`px-2 py-0.5 rounded text-xs whitespace-nowrap ${KIND_STYLE[r.kind] || "bg-gray-100"}`}>{ar ? r.kind_ar : r.kind_en}</span></td>
            <td className={`${num} text-green-700`}>{r.qty_in ? f3(r.qty_in) : ""}</td>
            <td className={`${num} text-red-700`}>{r.qty_out ? f3(r.qty_out) : ""}</td>
            <td className={num}>{f3(r.balance)}</td>
            <td className={num}>{f3(r.unit_cost)}</td>
            <td className={`${num} ${r.value < 0 ? "text-red-700" : ""}`}>{f3(r.value)}</td>
            <td className="p-2 text-gray-600">{r.document}{r.by && <div className="text-xs text-gray-400">{r.by}</div>}</td>
          </tr>
        ))}
        {d && d.rows.length === 0 && <tr><td colSpan={11} className="p-6 text-center text-gray-400">{t("mv_empty")}</td></tr>}
        </tbody>
      </table>
    </div>
  );
}

function UsageTab({ t, ar, brands, run }: Ctx) {
  const [picked, setBrand] = useState(0);
  const brand = picked || brands[0]?.id || 0;
  const first = useMemo(() => today().slice(0, 8) + "01", []);
  const [d1, setD1] = useState(first);
  const [d2, setD2] = useState(today());
  const [rows, setRows] = useState<Record<string, string | number | null>[]>([]);
  const show = () => run(async () => { const r = await apiFetch(`/api/inventory/usage?brand_id=${brand}&date_from=${d1}&date_to=${d2}`); const d = await r.json(); if (!r.ok) throw new Error(d.detail); setRows(d.rows); });
  const cols: [string, string][] = [["sold_qty", "sold"], ["production_qty", "in_prod"], ["expected_qty", "expected"], ["waste_qty", "waste"], ["count_qty", "count"], ["actual_qty", "actual"], ["expected_cost", "expected"], ["variance_cost", "variance"]];
  return (
    <div>
      <div className="flex flex-wrap gap-2 mb-3 items-center">
        <BrandPick ar={ar} brands={brands} value={brand} set={setBrand} />
        <label className="text-sm">{t("from")} <input className={input} type="date" value={d1} onChange={(e) => setD1(e.target.value)} /></label>
        <label className="text-sm">{t("to")} <input className={input} type="date" value={d2} onChange={(e) => setD2(e.target.value)} /></label>
        <button className={btn} disabled={!brand} onClick={show}>{t("show")}</button>
      </div>
      <table className="w-full text-sm">
        <thead><tr className="text-gray-500"><th className="text-start p-2">{t("unit_place")}</th><th className="text-start p-2">{t("ingredient")}</th>
          {cols.map(([k, l]) => <th key={k} className="text-start p-2">{t(l)}{k.endsWith("cost") ? ` (${t("cost")})` : ""}</th>)}<th className="text-start p-2">%</th></tr></thead>
        <tbody>{rows.map((r, n) => (
          <tr key={n} className="border-t">
            <td className="p-2">{ar ? r.branch_ar : r.branch}</td><td className="p-2">{ar ? r.name_ar || r.name : r.name} <span className="text-gray-400">{r.unit}</span></td>
            {cols.map(([k]) => <td key={k} className={`p-2 ${k === "variance_cost" && Number(r[k]) > 0 ? "text-red-600" : ""}`}>{f3(r[k] as number)}</td>)}
            <td className="p-2">{r.variance_pct == null ? "—" : `${r.variance_pct}%`}</td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}
