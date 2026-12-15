import { CheckerForm } from "@/components/CheckerForm";

export default function Home() {
  return (
    <>
      <div className="flex flex-col gap-2">
        <h1 className="text-2xl font-semibold">Check a job or internship offer</h1>
        <p className="text-muted">
          Paste the message and see which common scam warning signs it shows. No login needed.
        </p>
      </div>
      <CheckerForm />
    </>
  );
}
