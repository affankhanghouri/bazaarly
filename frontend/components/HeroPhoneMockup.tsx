"use client";

import { useEffect, useMemo, useState } from "react";

type StoreOffer = {
  name: string;
  price: number;
  delivery: string;
  score: string;
  color: string;
};

type PreviewProduct = {
  query: string;
  category: string;
  title: string;
  subtitle: string;
  image: string;
  stores: StoreOffer[];
};

const products: PreviewProduct[] = [
  {
    query: "wireless earbuds under 5000",
    category: "HEADPHONES",
    title: " Airdopes 141 Pro",
    subtitle: "Wireless Earbuds",
    image: "/demo/earbuds.jpeg",
    stores: [
      { name: "PriceOye", price: 2499, delivery: "Free delivery", score: "Trusted", color: "#1a73e8" },
      { name: "Daraz", price: 2899, delivery: "2-4 days", score: "Popular", color: "#F55A00" },
      { name: "Telemart", price: 3099, delivery: "3-5 days", score: "Verified", color: "#f97316" },
    ],
  },
  {
    query: "peshawari chappal leather",
    category: "FOOTWEAR",
    title: "Peshawari Chappal",
    subtitle: "Genuine Leather",
    image: "/demo/chappal.jpeg",
    stores: [
      { name: "Local Store", price: 3299, delivery: "Same city", score: "Best match", color: "#16a34a" },
      { name: "Daraz", price: 3899, delivery: "2-4 days", score: "Popular", color: "#F55A00" },
      { name: "ShopHive", price: 4199, delivery: "4-6 days", score: "Verified", color: "#0ea5e9" },
    ],
  },
  {
    query: "black graphic t shirt",
    category: "FASHION",
    title: "Levi's Men's Graphic T-Shirt",
    subtitle: "100% Cotton | Regular Fit",
    image: "/demo/tshirt.jpeg",
    stores: [
      { name: "Daraz", price: 1299, delivery: "2-4 days", score: "Cheapest", color: "#F55A00" },
      { name: "Outfitters", price: 1599, delivery: "3-5 days", score: "Official", color: "#111827" },
      { name: "Local Store", price: 1899, delivery: "Same city", score: "Nearby", color: "#16a34a" },
    ],
  },
];

function formatPrice(value: number) {
  return `Rs. ${value.toLocaleString()}`;
}

function StoreLogo({ store }: { store: StoreOffer }) {
  const initial = store.name
    .split(" ")
    .map((part) => part[0])
    .join("")
    .slice(0, 2);

  if (store.name === "Daraz") {
    return (
      <svg width="28" height="28" viewBox="0 0 32 32" fill="none" aria-hidden="true">
        <rect width="32" height="32" rx="9" fill="#F55A00" />
        <path d="M10 13h12l-1.4 10.5h-9.2L10 13Z" fill="white" />
        <path d="M13 13c0-1.7 1.3-3 3-3s3 1.3 3 3" stroke="white" strokeWidth="2" strokeLinecap="round" />
        <rect x="14.5" y="18" width="3" height="1.5" rx="0.75" fill="#F55A00" />
      </svg>
    );
  }

  if (store.name === "PriceOye") {
    return (
      <svg width="28" height="28" viewBox="0 0 32 32" fill="none" aria-hidden="true">
        <rect width="32" height="32" rx="9" fill="#1a73e8" />
        <path d="M9 10h8l6.5 6.5L16 24l-7-7v-7Z" stroke="white" strokeWidth="2" fill="none" strokeLinejoin="round" />
        <circle cx="19" cy="13" r="2" fill="white" />
      </svg>
    );
  }

  return (
    <div
      style={{
        width: 28,
        height: 28,
        borderRadius: 9,
        background: store.color,
        color: "white",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontSize: 10.5,
        fontWeight: 950,
      }}
    >
      {initial}
    </div>
  );
}

export default function HeroPhoneMockup() {
  const [activeIndex, setActiveIndex] = useState(0);
  const product = products[activeIndex];

  useEffect(() => {
    const timer = setInterval(() => {
      setActiveIndex((current) => (current + 1) % products.length);
    }, 3400);

    return () => clearInterval(timer);
  }, []);

  const rankedStores = useMemo(() => [...product.stores].sort((a, b) => a.price - b.price), [product]);
  const bestStore = rankedStores[0];
  const highestPrice = rankedStores[rankedStores.length - 1].price;
  const saving = highestPrice - bestStore.price;

  return (
    <div style={{ position: "relative", width: "100%", maxWidth: 400, margin: "0 auto" }} aria-hidden="true">
      <style>{`
        @keyframes compareCardIn {
          from { opacity: 0; transform: translateY(18px) scale(0.985); }
          to { opacity: 1; transform: translateY(0) scale(1); }
        }
        @keyframes scanLine {
          0% { transform: translateX(-115%); opacity: 0; }
          18% { opacity: 1; }
          72% { opacity: 1; }
          100% { transform: translateX(115%); opacity: 0; }
        }
        @keyframes winPulse {
          0%, 100% { box-shadow: 0 10px 24px rgba(34,197,94,0.16); }
          50% { box-shadow: 0 14px 32px rgba(34,197,94,0.28); }
        }
        @keyframes badgeFloat {
          0%, 100% { transform: translateY(0); }
          50% { transform: translateY(-8px); }
        }
      `}</style>

      <FloatingBadge left={-38} top={58} label="COMPARE" value="Same product, all prices" />
      <FloatingBadge right={-48} top={292} label="BEST DEAL" value={`${bestStore.name} ${formatPrice(bestStore.price)}`} />
      <FloatingBadge left={-28} bottom={90} label="SAVE" value={`${formatPrice(saving)} vs highest`} narrow />

      <div
        style={{
          position: "relative",
          height: 642,
          border: "10px solid #0f172a",
          borderRadius: 48,
          background: "#ffffff",
          overflow: "hidden",
          boxShadow: "0 30px 72px rgba(15,23,42,0.24), 0 10px 24px rgba(15,23,42,0.12)",
        }}
      >
        <div
          style={{
            position: "absolute",
            top: 16,
            left: "50%",
            transform: "translateX(-50%)",
            width: 124,
            height: 27,
            borderRadius: 999,
            background: "#0f172a",
            zIndex: 3,
          }}
        />

        <div
          style={{
            height: "100%",
            padding: "62px 20px 24px",
            background: "linear-gradient(180deg,#ecfdf5 0%,#ffffff 34%,#f8fafc 100%)",
          }}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              border: "1px solid #dcfce7",
              borderRadius: 16,
              background: "white",
              padding: "10px 13px",
              boxShadow: "0 3px 12px rgba(34,197,94,0.08)",
              marginBottom: 12,
              overflow: "hidden",
            }}
          >
            <span style={{ color: "#94a3b8", fontSize: 18, lineHeight: 1 }}>⌕</span>
            <span style={{ fontSize: 12.2, fontWeight: 700, color: "#334155", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
              {product.query}
            </span>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(3,1fr)", gap: 8, marginBottom: 14 }}>
            {["Search", "Compare", "Pick best"].map((tab, index) => {
              const active = index <= 1;
              return (
                <div
                  key={tab}
                  style={{
                    textAlign: "center",
                    borderRadius: 999,
                    border: `1px solid ${active ? "#bbf7d0" : "#e2e8f0"}`,
                    background: active ? "#f0fdf4" : "white",
                    color: active ? "#15803d" : "#64748b",
                    fontSize: 10.5,
                    fontWeight: 850,
                    padding: "6px 0",
                  }}
                >
                  {tab}
                </div>
              );
            })}
          </div>

          <div
            key={product.title}
            style={{
              position: "relative",
              border: "1px solid #dcfce7",
              borderRadius: 26,
              background: "rgba(255,255,255,0.96)",
              padding: 14,
              boxShadow: "0 16px 36px rgba(15,23,42,0.08)",
              overflow: "hidden",
              animation: "compareCardIn 520ms cubic-bezier(0.22,1,0.36,1)",
            }}
          >
            <div
              style={{
                position: "absolute",
                top: 0,
                bottom: 0,
                width: 96,
                background: "linear-gradient(90deg,rgba(255,255,255,0),rgba(34,197,94,0.12),rgba(255,255,255,0))",
                animation: "scanLine 1600ms ease-in-out",
                pointerEvents: "none",
              }}
            />

            <div style={{ display: "grid", gridTemplateColumns: "1.1fr 0.9fr", gap: 12, alignItems: "center", marginBottom: 12 }}>
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: 10.5, fontWeight: 950, letterSpacing: "0.08em", color: "#16a34a", marginBottom: 4 }}>
                  {product.category}
                </div>
                <div style={{ fontSize: 18, fontWeight: 950, lineHeight: 1.08, color: "#0f172a" }}>{product.title}</div>
                <div style={{ fontSize: 12, fontWeight: 650, color: "#64748b", marginTop: 5 }}>{product.subtitle}</div>
                <div style={{ marginTop: 12, fontSize: 11.5, fontWeight: 800, color: "#64748b" }}>Best price found</div>
                <div style={{ display: "flex", alignItems: "flex-end", gap: 8, marginTop: 3 }}>
                  <div style={{ fontSize: 28, fontWeight: 950, color: "#0f172a", lineHeight: 1 }}>{formatPrice(bestStore.price)}</div>
                  <div style={{ fontSize: 12, fontWeight: 850, color: "#16a34a", paddingBottom: 2 }}>-{formatPrice(saving)}</div>
                </div>
              </div>

              <div
                style={{
                  height: 150,
                  borderRadius: 22,
                  background: "linear-gradient(160deg,#f8fafc,#f0fdf4)",
                  border: "1px solid #dcfce7",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <img
                  src={product.image}
                  alt={product.title}
                  style={{ width: 130, height: 124, objectFit: "contain", filter: "drop-shadow(0 16px 14px rgba(15,23,42,0.18))" }}
                />
              </div>
            </div>

            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 6,
                border: "1px solid #86efac",
                borderRadius: 999,
                background: "#dcfce7",
                color: "#166534",
                fontSize: 11.5,
                fontWeight: 950,
                padding: "5px 10px",
                marginBottom: 12,
              }}
            >
              <span>✓</span>
              Cheapest on {bestStore.name}
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: 9 }}>
              {rankedStores.map((store, index) => (
                <StoreRow key={store.name} store={store} best={index === 0} saving={store.price - bestStore.price} />
              ))}
            </div>
          </div>

          <div style={{ display: "flex", justifyContent: "center", gap: 7, marginTop: 16 }}>
            {products.map((item, index) => (
              <button
                key={item.title}
                onClick={() => setActiveIndex(index)}
                style={{
                  width: index === activeIndex ? 28 : 8,
                  height: 8,
                  borderRadius: 999,
                  border: "none",
                  background: index === activeIndex ? "#22c55e" : "#d1d5db",
                  padding: 0,
                  transition: "all 180ms ease",
                  cursor: "pointer",
                }}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function FloatingBadge({
  label,
  value,
  narrow,
  top,
  bottom,
  left,
  right,
}: {
  label: string;
  value: string;
  narrow?: boolean;
  top?: number;
  bottom?: number;
  left?: number;
  right?: number;
}) {
  return (
    <div
      style={{
        position: "absolute",
        top,
        bottom,
        left,
        right,
        zIndex: 10,
        width: narrow ? 142 : "auto",
        maxWidth: 178,
        border: "1px solid #dcfce7",
        borderRadius: 17,
        background: "white",
        padding: "10px 13px",
        boxShadow: "0 14px 30px rgba(15,23,42,0.12)",
        animation: "badgeFloat 3.6s ease-in-out infinite",
      }}
    >
      <div style={{ fontSize: 10.5, fontWeight: 900, letterSpacing: "0.06em", color: "#16a34a", marginBottom: 3 }}>
        {label}
      </div>
      <div style={{ fontSize: 12.5, fontWeight: 850, lineHeight: 1.25, color: "#0f172a" }}>{value}</div>
    </div>
  );
}

function StoreRow({ store, best, saving }: { store: StoreOffer; best: boolean; saving: number }) {
  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "28px minmax(0,1fr) auto",
        alignItems: "center",
        gap: 10,
        border: `1.5px solid ${best ? "#86efac" : "#e2e8f0"}`,
        borderRadius: 16,
        background: best ? "#f0fdf4" : "#ffffff",
        padding: "9px 10px",
        animation: best ? "winPulse 2.2s ease-in-out infinite" : undefined,
      }}
    >
      <StoreLogo store={store} />

      <div style={{ minWidth: 0 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <span style={{ fontSize: 12.5, fontWeight: 900, color: "#0f172a", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {store.name}
          </span>
          {best && (
            <span style={{ fontSize: 9.5, fontWeight: 950, color: "#166534", background: "#dcfce7", borderRadius: 999, padding: "2px 6px" }}>
              BEST
            </span>
          )}
        </div>
        <div style={{ fontSize: 10.5, fontWeight: 700, color: "#64748b", marginTop: 2 }}>
          {store.delivery} · {store.score}
        </div>
      </div>

      <div style={{ textAlign: "right" }}>
        <div style={{ fontSize: 13.5, fontWeight: 950, color: best ? "#16a34a" : "#0f172a" }}>{formatPrice(store.price)}</div>
        <div style={{ fontSize: 10.5, fontWeight: 800, color: best ? "#16a34a" : "#94a3b8", marginTop: 2 }}>
          {best ? "Lowest" : `+${formatPrice(saving)}`}
        </div>
      </div>
    </div>
  );
}
