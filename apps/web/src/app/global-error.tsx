"use client";

// Last resort, when the page frame itself crashes. It can't use our styles or components.
export default function GlobalError({ retry }: { error: unknown; retry: () => void }) {
  return (
    <html lang="en">
      <body style={{ fontFamily: "sans-serif", padding: "1.5rem", lineHeight: 1.5 }}>
        <title>Something went wrong | HireSafe</title>
        <h1>Something went wrong</h1>
        <p>This is a problem on our side, not with your offer.</p>
        <button type="button" onClick={() => retry()} style={{ padding: "0.75rem 1rem" }}>
          Try again
        </button>
      </body>
    </html>
  );
}
