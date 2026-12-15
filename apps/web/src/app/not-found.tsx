import Link from "next/link";

export default function NotFound() {
  return (
    <>
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p>We couldn&apos;t find that page.</p>
      <Link href="/" className="text-accent underline">
        Go to the offer checker
      </Link>
    </>
  );
}
