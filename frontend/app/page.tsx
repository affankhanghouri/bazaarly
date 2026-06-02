"use client";

import { useState, useEffect, useRef, useMemo } from "react";
import { useAuth } from "../lib/AuthContext";
import LoginModal from "../components/LoginModal";
import ProductModal from "../components/ProductModal";
import HeroPhoneMockup from "../components/HeroPhoneMockup";
import { supabase } from "../lib/supabase";

type Product = {
  id: number;
  title: string;
  price: number;
  store: string;
  image_url: string;
  product_url: string;
  availability: string;
  category?: string;
  recommendation?: string;
  recommendation_reason?: string;
  buy_decision?: string;
  trust_label?: string;
  trust_score?: number;
  product_group_id?: string;
  group_title?: string;
  group_size?: number;
  group_min_price?: number;
  is_group_best_price?: boolean;
};

const POPULAR = ["iPhone 15", "Samsung S23", "AirPods", "Laptops", "Charger"];
const CATEGORIES = [
  { label: "Earbuds", icon: "🎧", query: "earbuds" },
  { label: "Mobiles", icon: "📱", query: "mobile phone" },
  { label: "Watches", icon: "⌚", query: "smart watch" },
  { label: "Chargers", icon: "⚡", query: "charger" },
  { label: "Laptops", icon: "💻", query: "laptop" },
];

const TRUST_PILLS = [
  { label: "Compare prices", value: "Daraz, PriceOye & more" },
  { label: "Save later", value: "Watchlist + alerts ready" },
  { label: "Shop smarter", value: "Best deal first" },
];

const SEARCH_IDEAS = [
  "wireless earbuds under 5000",
  "iPhone 12 PTA approved",
  "laptop for university",
];

type SortMode = "best" | "low" | "high";
type WatchlistIdMap = Map<number, string>;

function formatPrice(value: number) {
  return `Rs. ${Number(value || 0).toLocaleString()}`;
}

function productInStock(product: Product) {
  return (
    !product.availability ||
    product.availability.toLowerCase().includes("in stock") ||
    product.availability.toLowerCase() === "available"
  );
}

const STORE_COLORS: Record<string, string> = {
  Daraz: "#F55A00",
  PriceOye: "#1a73e8",
  "Mega.pk": "#22c55e",
  Telemart: "#f97316",
  Khaadi: "#16a34a",
  Sapphire: "#2563eb",
  Limelight: "#db2777",
  Outfitters: "#111827",
  "J.": "#7c3aed",
};

function StoreLogo({ store, size = 16 }: { store: string; size?: number }) {
  if (store === "Daraz") {
    return (
      <svg width={size} height={size} viewBox="0 0 32 32" fill="none">
        <rect width="32" height="32" rx="7" fill="#F55A00" />
        <path d="M10 13h12l-1.5 11H11.5L10 13Z" fill="white" />
        <path d="M13 13c0-1.657 1.343-3 3-3s3 1.343 3 3" stroke="white" strokeWidth="2" fill="none" strokeLinecap="round" />
        <rect x="14.5" y="18" width="3" height="1.5" rx="0.75" fill="#F55A00" />
      </svg>
    );
  }
  if (store === "PriceOye") {
    return (
      <svg width={size} height={size} viewBox="0 0 32 32" fill="none">
        <rect width="32" height="32" rx="7" fill="#1a73e8" />
        <circle cx="20" cy="12" r="2.5" fill="white" />
        <path d="M9 9h8l7 7-8 8-7-7V9Z" stroke="white" strokeWidth="2" fill="none" strokeLinejoin="round" />
        <circle cx="20" cy="12" r="1.5" fill="#1a73e8" />
      </svg>
    );
  }
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none">
      <rect width="32" height="32" rx="7" fill={STORE_COLORS[store] || "#9ca3af"} />
      <text x="16" y="21" textAnchor="middle" fill="white" fontSize="14" fontWeight="bold" fontFamily="Arial">
        {store[0]}
      </text>
    </svg>
  );
}

function SkeletonCard() {
  return (
    <div style={{ minWidth: 220, maxWidth: 220, background: "white", border: "1px solid #f1f5f9", borderRadius: 18, overflow: "hidden", boxShadow: "0 1px 4px rgba(0,0,0,0.04)" }}>
      <div style={{ height: 180, background: "#f8fafc", position: "relative", overflow: "hidden" }}>
        <div className="shimmer" style={{ position: "absolute", inset: 0 }} />
      </div>
      <div style={{ padding: "16px 16px 14px" }}>
        <div className="shimmer" style={{ height: 10, width: "40%", borderRadius: 6, marginBottom: 10 }} />
        <div className="shimmer" style={{ height: 13, width: "90%", borderRadius: 6, marginBottom: 6 }} />
        <div className="shimmer" style={{ height: 13, width: "70%", borderRadius: 6, marginBottom: 14 }} />
        <div className="shimmer" style={{ height: 20, width: "50%", borderRadius: 6, marginBottom: 14 }} />
        <div className="shimmer" style={{ height: 36, width: "100%", borderRadius: 10 }} />
      </div>
    </div>
  );
}

function SearchingOverlay({ query }: { query: string }) {
  const [dots, setDots] = useState(".");
  const steps = [
    "Understanding your search...",
    `Finding "${query}" across stores...`,
    "Comparing prices...",
    "Ranking best deals...",
  ];
  const [stepIdx, setStepIdx] = useState(0);
  useEffect(() => {
    const d = setInterval(() => setDots((v) => (v.length >= 3 ? "." : v + ".")), 400);
    const s = setInterval(() => setStepIdx((i) => (i + 1) % steps.length), 900);
    return () => { clearInterval(d); clearInterval(s); };
  }, []);
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: "56px 0", gap: 20 }}>
      <div style={{ position: "relative", width: 72, height: 72 }}>
        <div style={{ position: "absolute", inset: 0, borderRadius: "50%", border: "3px solid #f0fdf4", borderTopColor: "#22c55e", animation: "spin 0.8s linear infinite" }} />
        <div style={{ position: "absolute", inset: 8, borderRadius: "50%", border: "2px solid #f0fdf4", borderTopColor: "#86efac", animation: "spin 1.2s linear infinite reverse" }} />
        <div style={{ position: "absolute", inset: 16, borderRadius: "50%", background: "#f0fdf4", display: "flex", alignItems: "center", justifyContent: "center" }}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#22c55e" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="11" cy="11" r="8" /><path d="m21 21-4.35-4.35" />
          </svg>
        </div>
      </div>
      <div style={{ textAlign: "center" }}>
        <div style={{ fontSize: 15, fontWeight: 700, color: "#0f172a", marginBottom: 6 }}>{steps[stepIdx]}{dots}</div>
        <div style={{ fontSize: 12.5, color: "#94a3b8" }}>Checking PriceOye & Daraz for the best deals</div>
      </div>
      <div style={{ width: 220, height: 3, background: "#f1f5f9", borderRadius: 99, overflow: "hidden" }}>
        <div style={{ height: "100%", background: "linear-gradient(90deg, #22c55e, #86efac)", borderRadius: 99, animation: "progressBar 1.8s ease-in-out infinite" }} />
      </div>
    </div>
  );
}

function EmptyState({ query, onPick }: { query: string; onPick: (q: string) => void }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: "56px 24px", textAlign: "center" }}>
      <div style={{ width: 76, height: 76, background: "linear-gradient(160deg, #f8fafc, #f0fdf4)", border: "1px solid #dcfce7", borderRadius: 22, display: "flex", alignItems: "center", justifyContent: "center", marginBottom: 20, fontSize: 34 }}>🔍</div>
      <div style={{ fontSize: 18, fontWeight: 800, color: "#0f172a", marginBottom: 8 }}>No strong match for &quot;{query}&quot;</div>
      <div style={{ fontSize: 13.5, color: "#64748b", maxWidth: 360, lineHeight: 1.65, marginBottom: 22 }}>
        Try a more common product name, remove extra words, or start from one of these searches.
      </div>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", justifyContent: "center", marginBottom: 18 }}>
        {SEARCH_IDEAS.map((idea) => (
          <button key={idea} onClick={() => onPick(idea)} style={{ fontSize: 12.5, fontWeight: 650, color: "#15803d", background: "#f0fdf4", border: "1px solid #bbf7d0", borderRadius: 99, padding: "7px 13px", cursor: "pointer" }}>{idea}</button>
        ))}
      </div>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", justifyContent: "center" }}>
        {CATEGORIES.map((c) => (
          <button key={c.label} onClick={() => onPick(c.query)} style={{ fontSize: 12.5, fontWeight: 600, color: "#475569", background: "white", border: "1px solid #e2e8f0", borderRadius: 99, padding: "6px 14px", cursor: "pointer" }}>
            {c.icon} {c.label}
          </button>
        ))}
      </div>
    </div>
  );
}

function SearchError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 14, background: "#fff7ed", border: "1px solid #fed7aa", borderRadius: 16, padding: "14px 16px", marginBottom: 18 }}>
      <div>
        <div style={{ fontSize: 14, fontWeight: 800, color: "#9a3412", marginBottom: 3 }}>Search could not load</div>
        <div style={{ fontSize: 12.5, color: "#c2410c" }}>{message}</div>
      </div>
      <button onClick={onRetry} style={{ fontSize: 12.5, fontWeight: 800, color: "white", background: "#f97316", border: "none", borderRadius: 10, padding: "8px 13px", cursor: "pointer", flexShrink: 0 }}>Retry</button>
    </div>
  );
}

function PakistanSkyline() {
  return (
    <svg viewBox="0 0 760 400" xmlns="http://www.w3.org/2000/svg" style={{ position: "absolute", bottom: 0, right: 0, height: "100%", width: "66%", pointerEvents: "none" }} preserveAspectRatio="xMaxYMax meet" aria-hidden="true">
      <defs>
        <linearGradient id="skyFade" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="white" stopOpacity="1" />
          <stop offset="34%" stopColor="white" stopOpacity="0" />
          <stop offset="100%" stopColor="white" stopOpacity="0" />
        </linearGradient>
        <mask id="skyMask"><rect width="760" height="400" fill="white" /><rect width="760" height="400" fill="url(#skyFade)" /></mask>
        <linearGradient id="fillA" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#86efac" stopOpacity="0.5" /><stop offset="100%" stopColor="#bbf7d0" stopOpacity="0.28" /></linearGradient>
        <linearGradient id="fillB" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#6ee7b7" stopOpacity="0.42" /><stop offset="100%" stopColor="#a7f3d0" stopOpacity="0.22" /></linearGradient>
        <linearGradient id="fillC" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#4ade80" stopOpacity="0.38" /><stop offset="100%" stopColor="#86efac" stopOpacity="0.18" /></linearGradient>
      </defs>
      <g mask="url(#skyMask)" stroke="#86efac" strokeOpacity="0.55">
        <rect x="0" y="352" width="760" height="48" fill="#f0fdf4" opacity="0.55" stroke="none" />
        <line x1="60" y1="352" x2="760" y2="352" strokeWidth="1.5" />
        <g strokeWidth="1.3">
          <rect x="120" y="150" width="16" height="202" rx="4" fill="url(#fillA)" />
          <ellipse cx="128" cy="150" rx="11" ry="7" fill="url(#fillB)" />
          <path d="M122 146 Q128 136 134 146Z" fill="url(#fillB)" />
          <line x1="128" y1="136" x2="128" y2="122" strokeWidth="1.6" />
          <rect x="266" y="150" width="16" height="202" rx="4" fill="url(#fillA)" />
          <ellipse cx="274" cy="150" rx="11" ry="7" fill="url(#fillB)" />
          <path d="M268 146 Q274 136 280 146Z" fill="url(#fillB)" />
          <line x1="274" y1="136" x2="274" y2="122" strokeWidth="1.6" />
          <rect x="140" y="262" width="122" height="90" rx="3" fill="url(#fillA)" />
          <path d="M188 352 L188 312 Q201 296 214 312 L214 352 Z" fill="#f0fdf4" opacity="0.5" />
          <path d="M150 262 Q163 232 176 262 Z" fill="url(#fillB)" />
          <path d="M226 262 Q239 232 252 262 Z" fill="url(#fillB)" />
          <path d="M176 264 Q176 214 201 206 Q226 214 226 264 Z" fill="url(#fillA)" />
          <ellipse cx="201" cy="264" rx="25" ry="6" fill="url(#fillB)" />
          <line x1="201" y1="206" x2="201" y2="188" strokeWidth="1.8" />
          <path d="M196 196 Q201 184 206 196 Q201 200 196 196Z" fill="url(#fillB)" />
        </g>
        <g strokeWidth="1.3">
          <rect x="358" y="276" width="116" height="76" rx="3" fill="url(#fillC)" />
          {[372, 402, 432].map((x) => (<path key={x} d={`M${x} 352 L${x} 314 Q${x + 11} 300 ${x + 22} 314 L${x + 22} 352 Z`} fill="#f0fdf4" opacity="0.45" />))}
          <rect x="384" y="262" width="64" height="16" rx="2" fill="url(#fillC)" />
          <path d="M384 264 Q384 196 416 188 Q448 196 448 264 Z" fill="url(#fillB)" />
          <ellipse cx="416" cy="264" rx="32" ry="7" fill="url(#fillC)" />
          <line x1="416" y1="188" x2="416" y2="166" strokeWidth="2" />
          <path d="M410 175 Q416 162 422 175 Q416 180 410 175Z" fill="url(#fillB)" />
        </g>
        <g strokeWidth="1.3">
          <rect x="556" y="338" width="150" height="14" rx="2" fill="url(#fillA)" />
          <rect x="572" y="316" width="118" height="24" rx="2" fill="url(#fillA)" />
          {[588, 614, 640, 666].map((x) => (<path key={x} d={`M${x} 340 L${x} 326 Q${x + 8} 318 ${x + 16} 326 L${x + 16} 340 Z`} fill="#f0fdf4" opacity="0.4" />))}
          <path d="M598 316 L606 302 L676 302 L684 316 Z" fill="url(#fillB)" />
          <path d="M624 302 L628 150 L654 150 L658 302 Z" fill="url(#fillB)" />
          <line x1="635" y1="160" x2="635" y2="300" strokeOpacity="0.4" />
          <line x1="641" y1="155" x2="641" y2="300" strokeOpacity="0.4" />
          <line x1="647" y1="160" x2="647" y2="300" strokeOpacity="0.4" />
          <path d="M628 150 Q641 120 654 150 Z" fill="url(#fillA)" />
          <line x1="641" y1="120" x2="641" y2="96" strokeWidth="2" />
          <path d="M635 106 Q641 92 647 106 Q641 112 635 106Z" fill="url(#fillB)" />
        </g>
      </g>
    </svg>
  );
}

function getCategory(product: Product): string {
  if (product.category) return product.category;
  const t = product.title.toLowerCase();
  if (t.includes("watch")) return "Smart Watch";
  if (t.includes("earbud") || t.includes("tws") || t.includes("airpod")) return "Earbuds";
  if (t.includes("charger")) return "Charger";
  if (t.includes("phone") || t.includes("iphone") || t.includes("samsung")) return "Smartphone";
  if (t.includes("laptop")) return "Laptop";
  return "Electronics";
}

// ── ProductCard ───────────────────────────────────────────────────────────────
// Removed: recommendation badge, savingsText, buy_decision pill, Watch button
// Single CTA: "Go to Store" → product_url
// Image: falls back to store-initial placeholder (no /placeholder.png needed)
function ProductCard({
  product, saved, saving, onSave, onClick,
}: {
  product: Product; saved: boolean; saving: boolean;
  onSave: (e: React.MouseEvent) => void; onClick: () => void;
}) {
  const [hovered, setHovered] = useState(false);
  const [imgError, setImgError] = useState(false);
  const isInStock = productInStock(product);
  const storeColor = STORE_COLORS[product.store] || "#9ca3af";
  const hasImage = product.image_url && product.image_url.trim() !== "" && !imgError;

  return (
    <div
      onClick={onClick}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      style={{
        minWidth: 230, maxWidth: 230, background: "white",
        border: `1.5px solid ${hovered ? "#86efac" : "#f1f5f9"}`,
        borderRadius: 20, overflow: "hidden", position: "relative", cursor: "pointer",
        boxShadow: hovered ? "0 16px 44px rgba(34,197,94,0.14), 0 6px 18px rgba(0,0,0,0.07)" : "0 1px 5px rgba(0,0,0,0.04)",
        transition: "all 0.2s cubic-bezier(0.34,1.56,0.64,1)",
        transform: hovered ? "translateY(-5px)" : "translateY(0)",
      }}
    >
      {/* Save button */}
      <button
        onClick={(e) => { e.stopPropagation(); onSave(e); }}
        disabled={saving}
        style={{ position: "absolute", top: 10, right: 10, width: 34, height: 34, borderRadius: 99, border: saved ? "1.5px solid #86efac" : "1.5px solid #e2e8f0", background: saved ? "#f0fdf4" : "rgba(255,255,255,0.95)", display: "flex", alignItems: "center", justifyContent: "center", cursor: "pointer", zIndex: 5, boxShadow: "0 1px 6px rgba(0,0,0,0.10)", transition: "all 0.15s", opacity: saving ? 0.6 : 1 }}
      >
        {saving ? (
          <div style={{ width: 12, height: 12, border: "2px solid #22c55e", borderTopColor: "transparent", borderRadius: "50%", animation: "spin 0.6s linear infinite" }} />
        ) : saved ? (
          <svg width="14" height="14" viewBox="0 0 24 24" fill="#22c55e" stroke="none"><path d="M5 3a2 2 0 00-2 2v16l9-4 9 4V5a2 2 0 00-2-2H5z" /></svg>
        ) : (
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#64748b" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 3a2 2 0 00-2 2v16l9-4 9 4V5a2 2 0 00-2-2H5z" /></svg>
        )}
      </button>

      {/* Image area */}
      <div style={{ height: 184, background: "linear-gradient(160deg, #f8fafc 0%, #f0fdf4 100%)", display: "flex", alignItems: "center", justifyContent: "center", padding: 20, position: "relative", overflow: "hidden" }}>
        {hasImage ? (
          <img
            src={product.image_url}
            alt={product.title}
            style={{ maxWidth: "100%", maxHeight: 142, objectFit: "contain", transition: "transform 0.3s ease", transform: hovered ? "scale(1.07)" : "scale(1)" }}
            onError={() => setImgError(true)}
          />
        ) : (
          /* Store-initial placeholder — no external file needed */
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
            <div style={{ width: 56, height: 56, borderRadius: "50%", background: `${storeColor}18`, border: `2px solid ${storeColor}30`, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 22, fontWeight: 800, color: storeColor }}>
              {product.store.slice(0, 2).toUpperCase()}
            </div>
            <span style={{ fontSize: 11, color: "#94a3b8", fontWeight: 500 }}>No image</span>
          </div>
        )}
        {/* In stock badge */}
        <div style={{ position: "absolute", bottom: 8, left: 8, fontSize: 10.5, fontWeight: 800, color: isInStock ? "#166634" : "#ea580c", background: isInStock ? "#f0fdf4" : "#fff7ed", border: `1px solid ${isInStock ? "#bbf7d0" : "#fed7aa"}`, borderRadius: 99, padding: "3px 8px" }}>
          {isInStock ? "In stock" : "Out of stock"}
        </div>
      </div>

      {/* Card body */}
      <div style={{ padding: "14px 16px 16px" }}>
        {/* Category + store */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, marginBottom: 7 }}>
          <div style={{ fontSize: 10, fontWeight: 800, color: "#22c55e", textTransform: "uppercase", letterSpacing: "0.08em" }}>{getCategory(product)}</div>
          <div style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 10.5, fontWeight: 700, color: "#64748b" }}>
            <StoreLogo store={product.store} size={13} />
            {product.store}
          </div>
        </div>

        {/* Title */}
        <div style={{ fontSize: 13.2, fontWeight: 650, color: "#111827", lineHeight: 1.42, marginBottom: 10, display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden", minHeight: "2.85em" }}>
          {product.title}
        </div>

        {/* Price */}
        <div style={{ fontSize: 21, fontWeight: 950, color: "#0f172a", letterSpacing: "-0.025em", marginBottom: 12, lineHeight: 1 }}>
          {product.price > 0 ? formatPrice(product.price) : <span style={{ fontSize: 13, fontWeight: 600, color: "#94a3b8" }}>Price unavailable</span>}
        </div>

        {/* Single CTA */}
        <a
          href={product.product_url}
          target="_blank"
          rel="noopener noreferrer"
          onClick={(e) => e.stopPropagation()}
          style={{
            display: "flex", alignItems: "center", justifyContent: "center", gap: 6,
            width: "100%", padding: "10px 0",
            background: isInStock ? "#22c55e" : "#f1f5f9",
            color: isInStock ? "white" : "#94a3b8",
            borderRadius: 10, fontSize: 13.5, fontWeight: 800, textDecoration: "none",
            border: "none", cursor: isInStock ? "pointer" : "not-allowed",
            transition: "background 0.15s",
            pointerEvents: isInStock ? "auto" : "none",
            boxShadow: isInStock ? "0 1px 5px rgba(34,197,94,0.3)" : "none",
          }}
          onMouseEnter={(e) => { if (isInStock) e.currentTarget.style.background = "#16a34a"; }}
          onMouseLeave={(e) => { if (isInStock) e.currentTarget.style.background = "#22c55e"; }}
        >
          {isInStock ? (
            <>
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6"/>
                <polyline points="15 3 21 3 21 9"/>
                <line x1="10" y1="14" x2="21" y2="3"/>
              </svg>
              Go to Store
            </>
          ) : "Out of Stock"}
        </a>
      </div>
    </div>
  );
}

// ── Main Page ─────────────────────────────────────────────────
export default function Home() {
  const [query, setQuery] = useState("");
  const [activeSearch, setActiveSearch] = useState("");
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);
  const [showLogin, setShowLogin] = useState(false);
  const [watchlist, setWatchlist] = useState<Set<number>>(new Set());
  const [watchlistIds, setWatchlistIds] = useState<WatchlistIdMap>(new Map());
  const [savingId, setSavingId] = useState<number | null>(null);
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [activeCategory, setActiveCategory] = useState<string | null>(null);
  const [sortMode, setSortMode] = useState<SortMode>("best");
  const [onlyInStock, setOnlyInStock] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [isEnriching, setIsEnriching] = useState(false);
  const [isWide, setIsWide] = useState(false);
  const { user, signOut } = useAuth();
  const scrollRef = useRef<HTMLDivElement>(null);
  const resultsRef = useRef<HTMLDivElement>(null);
  const searchAbortRef = useRef<AbortController | null>(null);

  async function getAuthToken() {
    const { data } = await supabase.auth.getSession();
    return data.session?.access_token || null;
  }

  function getApiUrl() {
    return process.env.NEXT_PUBLIC_API_URL || "";
  }

  useEffect(() => {
    const check = () => setIsWide(window.innerWidth >= 1024);
    check();
    window.addEventListener("resize", check);
    return () => window.removeEventListener("resize", check);
  }, []);

  useEffect(() => {
    async function loadWatchlist() {
      if (!user) { setWatchlist(new Set()); setWatchlistIds(new Map()); return; }
      const apiUrl = getApiUrl();
      if (!apiUrl) return;
      const token = await getAuthToken();
      if (!token) return;
      try {
        const res = await fetch(`${apiUrl}/watchlist/${user.id}`, { headers: { Authorization: `Bearer ${token}` } });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        const items = data.watchlist || [];
        const idMap: WatchlistIdMap = new Map();
        for (const item of items) { idMap.set(Number(item.product_id), String(item.id)); }
        setWatchlist(new Set(idMap.keys()));
        setWatchlistIds(idMap);
      } catch (e) { console.error("Failed to load watchlist:", e); }
    }
    loadWatchlist();
  }, [user]);

  async function handleSearch(q?: string, silent = false) {
    const searchQuery = (q ?? query).trim();
    if (!searchQuery) return;
    if (!silent) setQuery(searchQuery);
    setActiveSearch(searchQuery);
    setErrorMsg("");
    setIsEnriching(false);
    setSortMode("best");
    setOnlyInStock(false);

    const apiUrl = getApiUrl();
    if (!apiUrl) {
      setProducts([]); setSearched(true);
      setErrorMsg("NEXT_PUBLIC_API_URL is not set. Connect your backend URL in .env.local.");
      return;
    }

    searchAbortRef.current?.abort();
    const ctrl = new AbortController();
    searchAbortRef.current = ctrl;

    setLoading(true); setProducts([]); setSearched(false);

    if (!silent) {
      setTimeout(() => { resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }, 100);
    }

    try {
      const fastRes = await fetch(`${apiUrl}/search/fast/?q=${encodeURIComponent(searchQuery)}`, { signal: ctrl.signal });
      if (!fastRes.ok) throw new Error(`HTTP ${fastRes.status}`);
      const fastData = await fastRes.json();
      const fastResults = fastData.results || [];
      if (!ctrl.signal.aborted) { setProducts(fastResults); setLoading(false); setSearched(true); if (fastResults.length > 0) setIsEnriching(true); }

      const fullRes = await fetch(`${apiUrl}/search/?q=${encodeURIComponent(searchQuery)}`, { signal: ctrl.signal });
      if (!fullRes.ok) throw new Error(`HTTP ${fullRes.status}`);
      const fullData = await fullRes.json();
      if (!ctrl.signal.aborted) { setProducts(fullData.results || []); setIsEnriching(false); setLoading(false); setSearched(true); }
    } catch (e: any) {
      if (e.name === "AbortError") return;
      console.error("Search failed:", e);
      setProducts([]); setIsEnriching(false);
      setErrorMsg("Could not fetch products. Check your API/server, then try again.");
      setLoading(false); setSearched(true);
    }
  }

  async function toggleSave(product: Product) {
    if (!user) { setShowLogin(true); return; }
    const apiUrl = getApiUrl();
    if (!apiUrl) { setErrorMsg("NEXT_PUBLIC_API_URL is not set."); return; }
    const token = await getAuthToken();
    if (!token) { setShowLogin(true); return; }
    setSavingId(product.id);
    const isSaved = watchlist.has(product.id);
    try {
      if (isSaved) {
        const watchlistId = watchlistIds.get(product.id);
        if (!watchlistId) throw new Error("Watchlist item id missing.");
        const res = await fetch(`${apiUrl}/watchlist/${watchlistId}`, { method: "DELETE", headers: { Authorization: `Bearer ${token}` } });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        setWatchlist((prev) => { const s = new Set(prev); s.delete(product.id); return s; });
        setWatchlistIds((prev) => { const m = new Map(prev); m.delete(product.id); return m; });
      } else {
        const res = await fetch(`${apiUrl}/watchlist/`, { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify({ user_id: user.id, product_id: String(product.id) }) });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        const item = data.watchlist_item;
        setWatchlist((prev) => new Set(prev).add(product.id));
        if (item?.id) { setWatchlistIds((prev) => { const m = new Map(prev); m.set(product.id, String(item.id)); return m; }); }
      }
    } catch (e) {
      console.error("Watchlist update failed:", e);
      setErrorMsg("Could not update watchlist. Please try again.");
    } finally { setSavingId(null); }
  }

  const scroll = (dir: "left" | "right") => {
    scrollRef.current?.scrollBy({ left: dir === "left" ? -260 : 260, behavior: "smooth" });
  };

  const visibleProducts = useMemo(() => {
    let list = [...products];
    if (onlyInStock) list = list.filter(productInStock);
    if (sortMode === "low") list.sort((a, b) => a.price - b.price);
    else if (sortMode === "high") list.sort((a, b) => b.price - a.price);
    else list.sort((a, b) => {
      const stockScore = Number(productInStock(b)) - Number(productInStock(a));
      if (stockScore !== 0) return stockScore;
      return a.price - b.price;
    });
    return list;
  }, [products, onlyInStock, sortMode]);

  const bestPrice = products.length ? Math.min(...products.map((p) => Number(p.price || 0))) : 0;
  const showResults = loading || searched;

  return (
    <main style={{ minHeight: "100vh", background: "white", color: "#111827", fontFamily: "system-ui,-apple-system,sans-serif" }}>
      <style>{`
        @keyframes spin { to { transform: rotate(360deg); } }
        @keyframes progressBar { 0% { width:0%;margin-left:0%; } 50% { width:70%;margin-left:15%; } 100% { width:0%;margin-left:100%; } }
        @keyframes shimmer { 0% { background-position:-400px 0; } 100% { background-position:400px 0; } }
        @keyframes fadeSlideUp { from { opacity:0;transform:translateY(16px); } to { opacity:1;transform:translateY(0); } }
        @keyframes phoneFloat { 0%,100% { transform:translateY(0); } 50% { transform:translateY(-12px); } }
        @keyframes badgeFloat { 0%,100% { transform:translateY(0); } 50% { transform:translateY(-9px); } }
        .shimmer { background:linear-gradient(90deg,#f1f5f9 25%,#e2e8f0 50%,#f1f5f9 75%);background-size:400px 100%;animation:shimmer 1.4s ease-in-out infinite; }
        .card-enter { animation:fadeSlideUp 0.35s ease both; }
        .phone-float { animation:phoneFloat 5s ease-in-out infinite; }
        .badge-float { animation:badgeFloat 3.6s ease-in-out infinite; }
        .badge-delay-1 { animation-delay:0.6s; }
        .badge-delay-2 { animation-delay:1.2s; }
        .no-scroll::-webkit-scrollbar { display:none; }
      `}</style>

      {selectedProduct && (
        <ProductModal product={selectedProduct} onClose={() => setSelectedProduct(null)} onSave={(p) => toggleSave(p)} isSaved={watchlist.has(selectedProduct.id)} />
      )}
      {showLogin && <LoginModal onClose={() => setShowLogin(false)} />}

      {/* ── Navbar ── */}
      <nav style={{ position: "sticky", top: 0, zIndex: 50, background: "rgba(255,255,255,0.92)", backdropFilter: "blur(12px)", borderBottom: "1px solid #f1f5f9" }}>
        <div style={{ maxWidth: 1280, margin: "0 auto", padding: "0 24px", height: 60, display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <a href="/" style={{ display: "flex", alignItems: "center", gap: 8, textDecoration: "none" }}>
            <div style={{ width: 32, height: 32, background: "#22c55e", borderRadius: 9, display: "flex", alignItems: "center", justifyContent: "center" }}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
                <path d="M6 2L3 6v14a2 2 0 002 2h14a2 2 0 002-2V6l-3-4z" />
                <line x1="3" y1="6" x2="21" y2="6" />
                <path d="M16 10a4 4 0 01-8 0" />
              </svg>
            </div>
            <span style={{ fontSize: 18, fontWeight: 700, color: "#22c55e", letterSpacing: "-0.02em" }}>bazaarly</span>
          </a>
          {isWide && (
            <div style={{ display: "flex", alignItems: "center", gap: 28 }}>
              {["Categories", "Deals", "Price Tracker", "How it works"].map((l) => (
                <span key={l} style={{ fontSize: 13.5, fontWeight: 500, color: "#64748b", cursor: "pointer", transition: "color 0.15s" }} onMouseEnter={(e) => (e.currentTarget.style.color = "#111827")} onMouseLeave={(e) => (e.currentTarget.style.color = "#64748b")}>{l}</span>
              ))}
            </div>
          )}
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            {user ? (
              <>
                <a href="/watchlist" style={{ display: "inline-flex", alignItems: "center", gap: 6, textDecoration: "none", fontSize: 13.5, fontWeight: 600, color: "#16a34a" }}>
                  Watchlist
                  {watchlist.size > 0 && (
                    <span style={{ background: "#22c55e", color: "white", fontSize: 10, fontWeight: 700, borderRadius: 99, minWidth: 18, height: 18, padding: "0 5px", display: "inline-flex", alignItems: "center", justifyContent: "center" }}>{watchlist.size}</span>
                  )}
                </a>
                <button onClick={() => signOut()} style={{ fontSize: 13, fontWeight: 500, color: "#64748b", background: "transparent", border: "1px solid #e2e8f0", borderRadius: 8, padding: "6px 14px", cursor: "pointer" }}>Sign out</button>
              </>
            ) : (
              <>
                <button onClick={() => setShowLogin(true)} style={{ fontSize: 13.5, fontWeight: 500, color: "#374151", background: "transparent", border: "none", cursor: "pointer", padding: "6px 4px" }}>Sign in</button>
                <button onClick={() => setShowLogin(true)} style={{ fontSize: 13.5, fontWeight: 600, color: "white", background: "#22c55e", border: "none", borderRadius: 9, padding: "8px 20px", cursor: "pointer" }} onMouseEnter={(e) => (e.currentTarget.style.background = "#16a34a")} onMouseLeave={(e) => (e.currentTarget.style.background = "#22c55e")}>Sign up</button>
              </>
            )}
          </div>
        </div>
      </nav>

      {/* ── Hero ── */}
      <section style={{ position: "relative", overflow: "hidden", background: "linear-gradient(170deg,#ffffff 0%,#f7fef9 50%,#f0fdf4 100%)" }}>
        {isWide && <PakistanSkyline />}
        {isWide && (
          <div style={{ position: "absolute", top: 0, bottom: 0, left: 0, width: "48%", background: "linear-gradient(to right,rgba(247,254,249,1) 0%,rgba(247,254,249,1) 70%,rgba(247,254,249,0) 100%)", zIndex: 2, pointerEvents: "none" }} />
        )}
        <div style={{ position: "relative", maxWidth: 1280, margin: "0 auto", padding: "0 24px", zIndex: 3 }}>
          <div style={{ display: "grid", gridTemplateColumns: isWide ? "1fr 1fr" : "1fr", gap: 32, alignItems: "center", paddingTop: 56, paddingBottom: 56 }}>
            <div>
              <div style={{ display: "inline-flex", alignItems: "center", gap: 6, background: "#f0fdf4", border: "1px solid #bbf7d0", borderRadius: 99, padding: "5px 12px", fontSize: 11.5, fontWeight: 600, color: "#15803d", marginBottom: 20 }}>
                <svg width="12" height="12" viewBox="0 0 24 24" fill="#22c55e"><path d="M12 2l2.4 7.4H22l-6.2 4.5 2.4 7.4L12 17l-6.2 4.3 2.4-7.4L2 9.4h7.6z" /></svg>
                AI Shopping Assistant for Pakistan
              </div>
              <h1 style={{ fontSize: isWide ? 50 : 34, fontWeight: 800, color: "#0f172a", lineHeight: 1.08, letterSpacing: "-0.03em", margin: 0 }}>Stop overpaying.</h1>
              <h1 style={{ fontSize: isWide ? 50 : 34, fontWeight: 800, color: "#22c55e", lineHeight: 1.08, letterSpacing: "-0.03em", margin: "0 0 16px" }}>Bazaarly finds the better deal.</h1>
              <p style={{ fontSize: 15, color: "#64748b", lineHeight: 1.65, marginBottom: 28, maxWidth: 450 }}>
                Search once and compare prices, availability and trusted stores across Pakistan — then save products to watch them later.
              </p>
              <div style={{ display: "flex", alignItems: "center", background: "white", border: "1.5px solid #e2e8f0", borderRadius: 14, padding: "6px 6px 6px 16px", boxShadow: "0 4px 24px rgba(0,0,0,0.07)", marginBottom: 14, maxWidth: 540 }}>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#9ca3af" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ flexShrink: 0, marginRight: 10 }}>
                  <circle cx="11" cy="11" r="8" /><path d="m21 21-4.35-4.35" />
                </svg>
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleSearch()}
                  placeholder="Try: earbuds under 5000, cheap iPhone 12..."
                  style={{ flex: 1, border: "none", outline: "none", fontSize: 14, color: "#1f2937", background: "transparent", padding: "8px 0" }}
                />
                <button
                  onClick={() => handleSearch()}
                  disabled={loading}
                  style={{ background: loading ? "#86efac" : "#22c55e", color: "white", border: "none", borderRadius: 10, padding: "10px 22px", fontSize: 13.5, fontWeight: 700, cursor: loading ? "not-allowed" : "pointer", flexShrink: 0, display: "flex", alignItems: "center", gap: 8, boxShadow: "0 1px 6px rgba(34,197,94,0.3)", transition: "background 0.15s" }}
                  onMouseEnter={(e) => { if (!loading) e.currentTarget.style.background = "#16a34a"; }}
                  onMouseLeave={(e) => { if (!loading) e.currentTarget.style.background = "#22c55e"; }}
                >
                  {loading ? (
                    <><div style={{ width: 14, height: 14, border: "2px solid rgba(255,255,255,0.4)", borderTopColor: "white", borderRadius: "50%", animation: "spin 0.7s linear infinite" }} />Searching</>
                  ) : "Search"}
                </button>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap", marginBottom: 22 }}>
                <span style={{ fontSize: 12, fontWeight: 600, color: "#94a3b8" }}>Popular:</span>
                {POPULAR.map((p) => (
                  <button key={p} onClick={() => handleSearch(p)} style={{ fontSize: 12, fontWeight: 500, color: "#475569", background: "white", border: "1px solid #e2e8f0", borderRadius: 99, padding: "4px 12px", cursor: "pointer", transition: "all 0.15s" }} onMouseEnter={(e) => { e.currentTarget.style.borderColor = "#86efac"; e.currentTarget.style.color = "#15803d"; e.currentTarget.style.background = "#f0fdf4"; }} onMouseLeave={(e) => { e.currentTarget.style.borderColor = "#e2e8f0"; e.currentTarget.style.color = "#475569"; e.currentTarget.style.background = "white"; }}>{p}</button>
                ))}
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(3,1fr)", gap: 8, maxWidth: 560 }}>
                {TRUST_PILLS.map((pill) => (
                  <div key={pill.label} style={{ background: "rgba(255,255,255,0.75)", border: "1px solid #dcfce7", borderRadius: 14, padding: "10px 12px" }}>
                    <div style={{ fontSize: 12.5, fontWeight: 800, color: "#0f172a", marginBottom: 2 }}>{pill.label}</div>
                    <div style={{ fontSize: 11.5, color: "#64748b" }}>{pill.value}</div>
                  </div>
                ))}
              </div>
            </div>
            {isWide && <HeroPhoneMockup />}
          </div>
        </div>
      </section>

      {/* ── Category pills ── */}
      <section style={{ borderBottom: "1px solid #f1f5f9", background: "white" }}>
        <div style={{ maxWidth: 1280, margin: "0 auto", padding: "16px 24px" }}>
          <div className="no-scroll" style={{ display: "flex", alignItems: "center", gap: 12, overflowX: "auto", scrollbarWidth: "none" }}>
            {CATEGORIES.map((cat) => {
              const isActive = activeCategory === cat.query;
              return (
                <button key={cat.label} onClick={() => { setActiveCategory(cat.query); handleSearch(cat.query); }} style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13, fontWeight: 600, color: isActive ? "#16a34a" : "#475569", background: isActive ? "#f0fdf4" : "white", border: `1.5px solid ${isActive ? "#86efac" : "#e2e8f0"}`, borderRadius: 99, padding: "7px 16px", cursor: "pointer", flexShrink: 0, transition: "all 0.15s" }} onMouseEnter={(e) => { if (!isActive) { e.currentTarget.style.borderColor = "#86efac"; e.currentTarget.style.color = "#16a34a"; } }} onMouseLeave={(e) => { if (!isActive) { e.currentTarget.style.borderColor = "#e2e8f0"; e.currentTarget.style.color = "#475569"; } }}>
                  <span style={{ fontSize: 15 }}>{cat.icon}</span>{cat.label}
                </button>
              );
            })}
          </div>
        </div>
      </section>

      {/* ── Results ── */}
      <div ref={resultsRef}>
        {showResults && (
          <section style={{ maxWidth: 1280, margin: "0 auto", padding: "36px 24px 64px" }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 24 }}>
              <div>
                <h2 style={{ fontSize: 19, fontWeight: 800, color: "#0f172a", margin: "0 0 2px" }}>
                  {loading ? (
                    <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
                      <div style={{ width: 16, height: 16, border: "2.5px solid #22c55e", borderTopColor: "transparent", borderRadius: "50%", animation: "spin 0.7s linear infinite", flexShrink: 0 }} />
                      Searching for &quot;{activeSearch}&quot;...
                    </span>
                  ) : products.length > 0 ? `Best deals for "${activeSearch}"` : `No results for "${activeSearch}"`}
                </h2>
                {!loading && products.length > 0 && (
                  <p style={{ fontSize: 12.5, color: "#94a3b8", margin: 0 }}>
                    {visibleProducts.length} of {products.length} products shown · best deal highlighted
                  </p>
                )}
              </div>
              {products.length > 0 && !loading && (
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  {[{ dir: "left" as const, path: "M15 19l-7-7 7-7" }, { dir: "right" as const, path: "M9 5l7 7-7 7" }].map(({ dir, path }) => (
                    <button key={dir} onClick={() => scroll(dir)} style={{ width: 34, height: 34, borderRadius: 99, background: "#0f172a", border: "none", cursor: "pointer", display: "flex", alignItems: "center", justifyContent: "center" }} onMouseEnter={(e) => (e.currentTarget.style.background = "#374151")} onMouseLeave={(e) => (e.currentTarget.style.background = "#0f172a")}>
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d={path} /></svg>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {!loading && errorMsg && <SearchError message={errorMsg} onRetry={() => handleSearch(activeSearch)} />}

            {isEnriching && (
              <div style={{ display: "flex", alignItems: "center", gap: 10, background: "#f0fdf4", border: "1px solid #bbf7d0", borderRadius: 12, padding: "10px 14px", marginBottom: 14, fontSize: 13, fontWeight: 600, color: "#15803d" }}>
                <div style={{ width: 14, height: 14, border: "2px solid #86efac", borderTopColor: "#16a34a", borderRadius: "50%", animation: "spin 0.7s linear infinite", flexShrink: 0 }} />
                Checking Telemart, Shophive, Czone and more stores...
              </div>
            )}

            {!loading && products.length > 0 && (
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 12, background: "#f8fafc", border: "1px solid #e2e8f0", borderRadius: 16, padding: "12px 14px", marginBottom: 18 }}>
                <div style={{ fontSize: 12.5, color: "#64748b" }}>
                  Cheapest found: <strong style={{ color: "#16a34a" }}>{formatPrice(bestPrice)}</strong>
                  <span style={{ marginLeft: 8 }}>· Tap a card for quick details</span>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                  <button onClick={() => setOnlyInStock((v) => !v)} style={{ fontSize: 12, fontWeight: 800, color: onlyInStock ? "#16a34a" : "#475569", background: onlyInStock ? "#f0fdf4" : "white", border: `1px solid ${onlyInStock ? "#86efac" : "#e2e8f0"}`, borderRadius: 99, padding: "7px 12px", cursor: "pointer" }}>In stock only</button>
                  <select value={sortMode} onChange={(e) => setSortMode(e.target.value as SortMode)} style={{ fontSize: 12, fontWeight: 700, color: "#334155", background: "white", border: "1px solid #e2e8f0", borderRadius: 10, padding: "7px 10px", outline: "none" }}>
                    <option value="best">Best value</option>
                    <option value="low">Price: low to high</option>
                    <option value="high">Price: high to low</option>
                  </select>
                </div>
              </div>
            )}

            {loading && (
              <>
                <SearchingOverlay query={activeSearch} />
                <div style={{ display: "flex", gap: 16, overflow: "hidden", paddingBottom: 12 }}>
                  {Array.from({ length: 5 }).map((_, i) => <SkeletonCard key={i} />)}
                </div>
              </>
            )}

            {!loading && products.length > 0 && visibleProducts.length > 0 && (
              <div ref={scrollRef} className="no-scroll" style={{ display: "flex", gap: 16, overflowX: "auto", paddingBottom: 12, scrollbarWidth: "none" }}>
                {visibleProducts.slice(0, 20).map((product, i) => (
                  <div key={product.id} className="card-enter" style={{ animationDelay: `${i * 40}ms` }}>
                    <ProductCard
                      product={product}
                      saved={watchlist.has(product.id)}
                      saving={savingId === product.id}
                      onSave={(e) => { e.stopPropagation(); toggleSave(product); }}
                      onClick={() => setSelectedProduct(product)}
                    />
                  </div>
                ))}
              </div>
            )}

            {!loading && searched && !errorMsg && (products.length === 0 || visibleProducts.length === 0) && (
              <EmptyState query={activeSearch} onPick={(q) => handleSearch(q)} />
            )}
          </section>
        )}

        {!showResults && (
          <section style={{ maxWidth: 1280, margin: "0 auto", padding: "36px 24px 64px" }}>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(200px,1fr))", gap: 12 }}>
              {[
                { icon: "🧮", title: "Compare Prices", desc: "From multiple stores" },
                { icon: "🛡️", title: "Trusted Sellers", desc: "Ratings & return policy" },
                { icon: "📈", title: "Price History", desc: "Track price trends" },
                { icon: "🔔", title: "Price Alerts", desc: "We notify, you save" },
              ].map((f) => (
                <div key={f.title} style={{ display: "flex", alignItems: "center", gap: 12, background: "white", border: "1px solid #f1f5f9", borderRadius: 14, padding: "14px 16px", boxShadow: "0 1px 4px rgba(0,0,0,0.04)" }}>
                  <div style={{ width: 40, height: 40, background: "#f0fdf4", borderRadius: 11, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0, fontSize: 20 }}>{f.icon}</div>
                  <div>
                    <div style={{ fontSize: 13, fontWeight: 700, color: "#111827", marginBottom: 2 }}>{f.title}</div>
                    <div style={{ fontSize: 11.5, color: "#94a3b8" }}>{f.desc}</div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}
      </div>
    </main>
  );
}