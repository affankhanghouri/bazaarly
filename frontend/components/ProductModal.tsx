"use client";

// ─────────────────────────────────────────────────────────────────────────────
// ProductCard.tsx  —  Bazaarly search results card
// ─────────────────────────────────────────────────────────────────────────────

type Product = {
  id: number;
  title: string;
  price: number;
  store: string;
  image_url: string;
  product_url: string;
  availability?: string;
  category?: string;
  match_score?: number;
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
  attributes?: Record<string, string[]>;
};

type Props = {
  product: Product;
  isSaved: boolean;
  onCardClick: (product: Product) => void;
  onSave: (product: Product) => void;
};

// ── Store brand colors ────────────────────────────────────────────────────────
const STORE_COLORS: Record<string, string> = {
  Daraz:        "#f97316",
  PriceOye:     "#0ea5e9",
  "Mega.pk":    "#22c55e",
  Telemart:     "#f97316",
  Khaadi:       "#16a34a",
  Sapphire:     "#2563eb",
  Limelight:    "#db2777",
  Outfitters:   "#111827",
  "J.":         "#7c3aed",
};

// ── Save / Bookmark icon ──────────────────────────────────────────────────────
function BookmarkIcon({ filled }: { filled: boolean }) {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill={filled ? "#22c55e" : "none"} stroke={filled ? "#22c55e" : "#94a3b8"} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M19 21l-7-5-7 5V5a2 2 0 012-2h10a2 2 0 012 2z" />
    </svg>
  );
}

// ── Placeholder SVG when no image available ───────────────────────────────────
function ImagePlaceholder({ store, storeColor }: { store: string; storeColor: string }) {
  const initials = store.slice(0, 2).toUpperCase();
  return (
    <div style={{
      width:           "100%",
      height:          "100%",
      display:         "flex",
      flexDirection:   "column",
      alignItems:      "center",
      justifyContent:  "center",
      gap:             8,
      background:      "#f8fafc",
    }}>
      <div style={{
        width:          52,
        height:         52,
        borderRadius:   "50%",
        background:     `${storeColor}18`,
        border:         `2px solid ${storeColor}30`,
        display:        "flex",
        alignItems:     "center",
        justifyContent: "center",
        fontSize:       18,
        fontWeight:     800,
        color:          storeColor,
        letterSpacing:  "0.02em",
      }}>
        {initials}
      </div>
      <span style={{ fontSize: 11, color: "#94a3b8", fontWeight: 500 }}>No image available</span>
    </div>
  );
}

// ── Main ProductCard ──────────────────────────────────────────────────────────
export default function ProductCard({ product: p, isSaved, onCardClick, onSave }: Props) {
  const storeColor  = STORE_COLORS[p.store] || "#9ca3af";
  const isOutOfStock = p.availability?.toLowerCase().includes("out");
  const hasImage     = p.image_url && p.image_url.trim() !== "" && p.image_url !== "/placeholder.png";

  return (
    <div
      onClick={() => onCardClick(p)}
      style={{
        position:      "relative",
        background:    "white",
        border:        "1px solid #e8edf2",
        borderRadius:  16,
        overflow:      "hidden",
        cursor:        "pointer",
        display:       "flex",
        flexDirection: "column",
        transition:    "box-shadow 0.18s, transform 0.18s, border-color 0.18s",
        boxShadow:     "0 1px 4px rgba(15,23,42,0.06)",
      }}
      onMouseEnter={(e) => {
        e.currentTarget.style.boxShadow   = "0 8px 28px rgba(15,23,42,0.12)";
        e.currentTarget.style.transform   = "translateY(-2px)";
        e.currentTarget.style.borderColor = "#c8d6e5";
      }}
      onMouseLeave={(e) => {
        e.currentTarget.style.boxShadow   = "0 1px 4px rgba(15,23,42,0.06)";
        e.currentTarget.style.transform   = "translateY(0)";
        e.currentTarget.style.borderColor = "#e8edf2";
      }}
    >

      {/* ── Save button (top-right) ── */}
      <button
        onClick={(e) => { e.stopPropagation(); onSave(p); }}
        title={isSaved ? "Remove from watchlist" : "Save to watchlist"}
        style={{
          position:       "absolute",
          top:            10,
          right:          10,
          zIndex:         2,
          width:          30,
          height:         30,
          borderRadius:   "50%",
          background:     isSaved ? "#f0fdf4" : "rgba(255,255,255,0.9)",
          border:         isSaved ? "1px solid #bbf7d0" : "1px solid #e2e8f0",
          display:        "flex",
          alignItems:     "center",
          justifyContent: "center",
          cursor:         "pointer",
          backdropFilter: "blur(4px)",
          transition:     "all 0.15s",
          boxShadow:      "0 1px 4px rgba(0,0,0,0.08)",
        }}
        onMouseEnter={(e) => { e.currentTarget.style.transform = "scale(1.12)"; }}
        onMouseLeave={(e) => { e.currentTarget.style.transform = "scale(1)"; }}
      >
        <BookmarkIcon filled={isSaved} />
      </button>

      {/* ── Product image ── */}
      <div style={{
        position:       "relative",
        width:          "100%",
        height:         180,
        background:     "#f8fafc",
        display:        "flex",
        alignItems:     "center",
        justifyContent: "center",
        overflow:       "hidden",
        borderBottom:   "1px solid #f1f5f9",
      }}>
        {hasImage ? (
          <img
            src={p.image_url}
            alt={p.title}
            style={{
              maxWidth:   "85%",
              maxHeight:  "85%",
              objectFit:  "contain",
              transition: "transform 0.22s",
            }}
            onError={(e) => {
              // Hide broken img and let the placeholder show
              (e.target as HTMLImageElement).style.display = "none";
              const parent = (e.target as HTMLImageElement).parentElement;
              if (parent) {
                parent.setAttribute("data-no-image", "true");
                const ph = parent.querySelector("[data-placeholder]") as HTMLElement | null;
                if (ph) ph.style.display = "flex";
              }
            }}
            onMouseEnter={(e) => { (e.target as HTMLImageElement).style.transform = "scale(1.05)"; }}
            onMouseLeave={(e) => { (e.target as HTMLImageElement).style.transform = "scale(1)"; }}
          />
        ) : null}

        {/* Placeholder shown when no image or image fails to load */}
        <div
          data-placeholder
          style={{
            display:        hasImage ? "none" : "flex",
            position:       "absolute",
            inset:          0,
          }}
        >
          <ImagePlaceholder store={p.store} storeColor={storeColor} />
        </div>

        {isOutOfStock && (
          <div style={{
            position:       "absolute",
            inset:          0,
            background:     "rgba(255,255,255,0.7)",
            display:        "flex",
            alignItems:     "center",
            justifyContent: "center",
          }}>
            <span style={{
              fontSize:     11,
              fontWeight:   800,
              color:        "#94a3b8",
              background:   "white",
              border:       "1px solid #e2e8f0",
              padding:      "4px 12px",
              borderRadius: 99,
            }}>
              Out of Stock
            </span>
          </div>
        )}
      </div>

      {/* ── Card body ── */}
      <div style={{ padding: "14px 14px 0 14px", flex: 1, display: "flex", flexDirection: "column" }}>

        {/* Store pill */}
        <div style={{ display: "flex", alignItems: "center", gap: 5, marginBottom: 8 }}>
          <span style={{
            width:       7,
            height:      7,
            borderRadius: "50%",
            background:  storeColor,
            flexShrink:  0,
            display:     "inline-block",
          }} />
          <span style={{ fontSize: 11, color: "#64748b", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.04em" }}>
            {p.store}
          </span>
          {p.availability && !isOutOfStock && (
            <span style={{
              marginLeft:   "auto",
              fontSize:     10,
              fontWeight:   700,
              color:        "#16a34a",
              background:   "#dcfce7",
              padding:      "2px 7px",
              borderRadius: 99,
            }}>
              In stock
            </span>
          )}
        </div>

        {/* Title */}
        <div style={{
          fontSize:        13.5,
          fontWeight:      700,
          color:           "#0f172a",
          lineHeight:      1.35,
          marginBottom:    10,
          display:         "-webkit-box",
          WebkitLineClamp: 2,
          WebkitBoxOrient: "vertical" as const,
          overflow:        "hidden",
        }}>
          {p.title}
        </div>

        {/* Price */}
        <div style={{ marginBottom: 14 }}>
          {p.price > 0 ? (
            <span style={{ fontSize: 19, fontWeight: 900, color: "#0f172a", letterSpacing: "-0.02em", lineHeight: 1 }}>
              Rs. {p.price.toLocaleString()}
            </span>
          ) : (
            <span style={{ fontSize: 13, fontWeight: 600, color: "#94a3b8" }}>
              Price unavailable
            </span>
          )}
        </div>

      </div>

      {/* ── CTA: Go to Store ── */}
      <div style={{ padding: "0 14px 14px 14px" }}>
        <a
          href={p.product_url}
          target="_blank"
          rel="noopener noreferrer"
          onClick={(e) => e.stopPropagation()}
          style={{
            display:        "flex",
            alignItems:     "center",
            justifyContent: "center",
            gap:            6,
            width:          "100%",
            padding:        "10px 0",
            background:     isOutOfStock ? "#f1f5f9" : "#22c55e",
            color:          isOutOfStock ? "#94a3b8" : "white",
            borderRadius:   10,
            fontSize:       13.5,
            fontWeight:     800,
            textDecoration: "none",
            border:         "none",
            cursor:         isOutOfStock ? "not-allowed" : "pointer",
            transition:     "background 0.15s, transform 0.1s",
            pointerEvents:  isOutOfStock ? "none" : "auto",
            letterSpacing:  "0.01em",
          }}
          onMouseEnter={(e) => { if (!isOutOfStock) (e.currentTarget.style.background = "#16a34a"); }}
          onMouseLeave={(e) => { if (!isOutOfStock) (e.currentTarget.style.background = "#22c55e"); }}
        >
          {isOutOfStock ? "Out of Stock" : (
            <>
              {/* External link icon */}
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6"/>
                <polyline points="15 3 21 3 21 9"/>
                <line x1="10" y1="14" x2="21" y2="3"/>
              </svg>
              Go to Store
            </>
          )}
        </a>
      </div>

    </div>
  );
}