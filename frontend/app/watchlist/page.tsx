"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "../../lib/AuthContext";
import { supabase } from "../../lib/supabase";

type Product = {
  id: number;
  title: string;
  price: number;
  store: string;
  image_url: string;
  product_url: string;
};

type WatchlistItem = {
  id: number;
  product_id: number;
  target_price: number | null;
  products: Product | Product[] | null;
};

const STORE_COLORS: Record<string, string> = {
  PriceOye: "#a855f7",
  Daraz: "#f97316",
  "Mega.pk": "#3b82f6",
  Telemart: "#f97316",
};

function getProduct(item: WatchlistItem): Product | null {
  if (!item.products) return null;
  if (Array.isArray(item.products)) return item.products[0] ?? null;
  return item.products;
}

export default function WatchlistPage() {
  const { user, loading, signOut } = useAuth();
  const router = useRouter();
  const [items, setItems] = useState<WatchlistItem[]>([]);
  const [fetching, setFetching] = useState(true);
  const [targetPrices, setTargetPrices] = useState<Record<number, string>>({});
  const [saving, setSaving] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) router.push("/");
  }, [user, loading]);

  useEffect(() => {
    if (!user) return;
    fetchWatchlist();
  }, [user]);

  async function fetchWatchlist() {
    setFetching(true);
    setError(null);
    try {
      // Step 1: fetch watchlist rows
      const { data: watchlistData, error: wErr } = await supabase
        .from("watchlist")
        .select("id, product_id, target_price")
        .eq("user_id", user!.id)
        .order("created_at", { ascending: false });

      if (wErr) throw wErr;
      if (!watchlistData || watchlistData.length === 0) {
        setItems([]);
        return;
      }

      // Step 2: fetch products separately for each product_id
      const productIds = watchlistData.map((w: any) => w.product_id);
      const { data: productsData, error: pErr } = await supabase
        .from("products")
        .select("id, title, price, store, image_url, product_url")
        .in("id", productIds);

      if (pErr) throw pErr;

      // Step 3: merge
      const productMap: Record<number, Product> = {};
      (productsData || []).forEach((p: Product) => {
        productMap[p.id] = p;
      });

      const merged: WatchlistItem[] = watchlistData.map((w: any) => ({
        id: w.id,
        product_id: w.product_id,
        target_price: w.target_price,
        products: productMap[w.product_id] ?? null,
      }));

      setItems(merged);

      const targets: Record<number, string> = {};
      watchlistData.forEach((w: any) => {
        if (w.target_price) targets[w.id] = String(w.target_price);
      });
      setTargetPrices(targets);
    } catch (err: any) {
      console.error("Watchlist fetch error:", err);
      setError(err?.message ?? "Failed to load watchlist.");
    } finally {
      setFetching(false);
    }
  }

  async function removeItem(watchlistId: number) {
    await supabase.from("watchlist").delete().eq("id", watchlistId);
    setItems((prev) => prev.filter((i) => i.id !== watchlistId));
  }

  async function saveTargetPrice(watchlistId: number) {
    setSaving(watchlistId);
    const val = targetPrices[watchlistId];
    const price = val ? parseInt(val.replace(/[^0-9]/g, "")) : null;
    await supabase.from("watchlist").update({ target_price: price }).eq("id", watchlistId);
    // Update local state so the "✓ Alert set" badge shows immediately
    setItems((prev) =>
      prev.map((i) => (i.id === watchlistId ? { ...i, target_price: price } : i))
    );
    setSaving(null);
  }

  if (loading || fetching) {
    return (
      <main className="min-h-screen bg-[#f8fafc] flex items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-2 border-green-500 border-t-transparent rounded-full animate-spin" />
          <div className="text-sm text-gray-400">Loading your watchlist...</div>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#f8fafc] text-gray-900 font-sans">
      {/* Navbar */}
      <nav className="bg-white border-b border-gray-100 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <a href="/" className="flex items-center gap-2 no-underline">
            <div className="flex items-center justify-center"
              style={{ width: 32, height: 32, background: "#22c55e", borderRadius: 9 }}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
                <path d="M6 2L3 6v14a2 2 0 002 2h14a2 2 0 002-2V6l-3-4z" />
                <line x1="3" y1="6" x2="21" y2="6" />
                <path d="M16 10a4 4 0 01-8 0" />
              </svg>
            </div>
            <span style={{ fontSize: 18, fontWeight: 700, color: "#22c55e", letterSpacing: "-0.02em" }}>bazaarly</span>
          </a>
          <div className="flex items-center gap-4">
            <a href="/" className="text-sm text-gray-500 hover:text-gray-700 no-underline">← Back to search</a>
            <span className="text-sm text-gray-400 hidden md:block">{user?.email}</span>
            <button onClick={() => signOut()}
              style={{ fontSize: 13, fontWeight: 500, color: "#64748b", background: "transparent", border: "1px solid #e2e8f0", borderRadius: 8, padding: "6px 14px", cursor: "pointer" }}>
              Sign out
            </button>
          </div>
        </div>
      </nav>

      <section className="max-w-4xl mx-auto px-6 py-10">
        {/* Header */}
        <div className="mb-8">
          <h1 style={{ fontSize: 24, fontWeight: 800, color: "#0f172a", marginBottom: 4 }}>🔖 My Watchlist</h1>
          <p style={{ fontSize: 13.5, color: "#64748b" }}>
            {items.length} saved {items.length === 1 ? "product" : "products"}
            {items.length > 0 && " — set a target price to get alerted when it drops"}
          </p>
        </div>

        {/* Error banner */}
        {error && (
          <div style={{ background: "#fef2f2", border: "1px solid #fecaca", borderRadius: 12, padding: "12px 16px", marginBottom: 20, fontSize: 13.5, color: "#dc2626" }}>
            ⚠️ {error}
          </div>
        )}

        {/* Empty state */}
        {items.length === 0 && !error ? (
          <div style={{ textAlign: "center", padding: "64px 0", background: "white", borderRadius: 20, border: "1px solid #f1f5f9" }}>
            <div style={{ fontSize: 56, marginBottom: 16 }}>🏷️</div>
            <div style={{ fontSize: 18, fontWeight: 700, color: "#0f172a", marginBottom: 8 }}>No saved products yet</div>
            <div style={{ fontSize: 13.5, color: "#94a3b8", marginBottom: 28 }}>
              Search for products and click the save button to add them here.
            </div>
            <a href="/" style={{ display: "inline-block", background: "#22c55e", color: "white", padding: "10px 28px", borderRadius: 12, fontSize: 14, fontWeight: 700, textDecoration: "none" }}>
              Start searching
            </a>
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {items.map((item) => {
              const p = getProduct(item);

              // Fallback row if product data still missing
              if (!p) {
                return (
                  <div key={item.id} style={{ background: "white", border: "1px solid #f1f5f9", borderRadius: 16, padding: "16px 20px", display: "flex", alignItems: "center", gap: 16 }}>
                    <div style={{ width: 64, height: 64, background: "#f1f5f9", borderRadius: 12, flexShrink: 0 }} />
                    <div style={{ flex: 1 }}>
                      <div style={{ fontSize: 13, color: "#94a3b8" }}>Product #{item.product_id} — data unavailable</div>
                    </div>
                    <button onClick={() => removeItem(item.id)}
                      style={{ fontSize: 12, color: "#ef4444", background: "none", border: "none", cursor: "pointer", fontWeight: 600 }}>
                      Remove
                    </button>
                  </div>
                );
              }

              const storeColor = STORE_COLORS[p.store] || "#9ca3af";

              return (
                <div key={item.id}
                  style={{ background: "white", border: "1px solid #f1f5f9", borderRadius: 16, padding: "16px 20px", display: "flex", alignItems: "center", gap: 16, boxShadow: "0 1px 4px rgba(0,0,0,0.04)", transition: "box-shadow 0.15s" }}
                  onMouseEnter={(e) => (e.currentTarget.style.boxShadow = "0 4px 18px rgba(0,0,0,0.08)")}
                  onMouseLeave={(e) => (e.currentTarget.style.boxShadow = "0 1px 4px rgba(0,0,0,0.04)")}
                >
                  {/* Image */}
                  <div style={{ width: 72, height: 72, background: "#f8fafc", borderRadius: 12, border: "1px solid #f1f5f9", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0, overflow: "hidden" }}>
                    <img
                      src={p.image_url || "/placeholder.png"}
                      alt={p.title}
                      style={{ maxWidth: "100%", maxHeight: "100%", objectFit: "contain" }}
                      onError={(e) => { (e.target as HTMLImageElement).src = "/placeholder.png"; }}
                    />
                  </div>

                  {/* Info */}
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: 13.5, fontWeight: 600, color: "#0f172a", marginBottom: 4, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                      {p.title}
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 4 }}>
                      <div style={{ width: 8, height: 8, borderRadius: "50%", background: storeColor, flexShrink: 0 }} />
                      <span style={{ fontSize: 11.5, color: "#64748b" }}>{p.store}</span>
                    </div>
                    <div style={{ fontSize: 18, fontWeight: 800, color: "#0f172a", letterSpacing: "-0.02em" }}>
                      Rs. {p.price.toLocaleString()}
                    </div>
                  </div>

                  {/* Target price setter */}
                  <div style={{ display: "flex", flexDirection: "column", gap: 6, alignItems: "flex-end", flexShrink: 0 }}>
                    <div style={{ fontSize: 11, color: "#94a3b8", fontWeight: 600 }}>🔔 Alert me at:</div>
                    <div style={{ display: "flex", gap: 6 }}>
                      <input
                        value={targetPrices[item.id] || ""}
                        onChange={(e) => setTargetPrices((prev) => ({ ...prev, [item.id]: e.target.value }))}
                        placeholder="Rs. 0"
                        style={{ width: 96, border: "1.5px solid #e2e8f0", borderRadius: 10, padding: "7px 12px", fontSize: 13, outline: "none", color: "#1f2937", transition: "border-color 0.15s" }}
                        onFocus={(e) => (e.target.style.borderColor = "#86efac")}
                        onBlur={(e) => (e.target.style.borderColor = "#e2e8f0")}
                      />
                      <button
                        onClick={() => saveTargetPrice(item.id)}
                        disabled={saving === item.id}
                        style={{ background: "#22c55e", color: "white", border: "none", borderRadius: 10, padding: "7px 14px", fontSize: 12, fontWeight: 700, cursor: "pointer", opacity: saving === item.id ? 0.6 : 1, transition: "background 0.15s" }}
                        onMouseEnter={(e) => { if (saving !== item.id) (e.currentTarget.style.background = "#16a34a"); }}
                        onMouseLeave={(e) => { (e.currentTarget.style.background = "#22c55e"); }}
                      >
                        {saving === item.id ? "..." : "Set"}
                      </button>
                    </div>
                    {item.target_price && (
                      <div style={{ fontSize: 10.5, color: "#22c55e", fontWeight: 600 }}>
                        ✓ Alert set at Rs. {Number(item.target_price).toLocaleString()}
                      </div>
                    )}
                  </div>

                  {/* Actions */}
                  <div style={{ display: "flex", flexDirection: "column", gap: 8, alignItems: "center", flexShrink: 0, paddingLeft: 8 }}>
                    <a href={p.product_url} target="_blank" rel="noopener noreferrer"
                      style={{ fontSize: 13, fontWeight: 700, color: "#22c55e", textDecoration: "none", padding: "6px 14px", border: "1.5px solid #bbf7d0", borderRadius: 9, background: "#f0fdf4", transition: "all 0.15s", whiteSpace: "nowrap" }}
                      onMouseEnter={(e) => { e.currentTarget.style.background = "#22c55e"; e.currentTarget.style.color = "white"; }}
                      onMouseLeave={(e) => { e.currentTarget.style.background = "#f0fdf4"; e.currentTarget.style.color = "#22c55e"; }}
                    >
                      View →
                    </a>
                    <button onClick={() => removeItem(item.id)}
                      style={{ fontSize: 11.5, fontWeight: 600, color: "#f87171", background: "none", border: "none", cursor: "pointer", padding: "2px 4px", transition: "color 0.15s" }}
                      onMouseEnter={(e) => (e.currentTarget.style.color = "#dc2626")}
                      onMouseLeave={(e) => (e.currentTarget.style.color = "#f87171")}
                    >
                      Remove
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </main>
  );
}