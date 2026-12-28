// Public addresses only. There are no secrets in the extension.
type Addresses = { api: string; site: string };

const LOCAL: Addresses = { api: "http://localhost:8000", site: "http://localhost:3000" };
const LIVE: Addresses = {
  api: "https://api-production-af28ec72.up.railway.app",
  site: "https://web-production-e2b94059.up.railway.app",
};

// Only a production build talks to the live API. Everything else stays on this computer.
export function addressesFor(mode: string): Addresses {
  return mode === "production" ? LIVE : LOCAL;
}

export function reportUrl(site: string, id: string): string {
  return `${site}/report/${encodeURIComponent(id)}`;
}
