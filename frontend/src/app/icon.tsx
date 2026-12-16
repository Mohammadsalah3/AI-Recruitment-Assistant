import { ImageResponse } from "next/og";

export const size = { width: 32, height: 32 };
export const contentType = "image/png";

export default function Icon() {
  return new ImageResponse(
    (
      // Three bars of decreasing length: a ranked shortlist (matches the header wordmark).
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 3,
          padding: "0 6px",
          background: "#0F6B58",
          borderRadius: 6,
        }}
      >
        <div style={{ height: 4, width: "100%", borderRadius: 2, background: "#FFFFFF" }} />
        <div style={{ height: 4, width: "75%", borderRadius: 2, background: "rgba(255,255,255,0.8)" }} />
        <div style={{ height: 4, width: "50%", borderRadius: 2, background: "#F2B630" }} />
      </div>
    ),
    { ...size }
  );
}
