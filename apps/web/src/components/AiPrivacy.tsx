// What the privacy page says about the AI reading step. The Anthropic text stays inactive until
// the real LLM is switched on: NEXT_PUBLIC_LLM_PROVIDER must match the worker's LLM_PROVIDER.
export const ACTIVE_LLM_PROVIDER = process.env.NEXT_PUBLIC_LLM_PROVIDER ?? "fake";

export function AiPrivacy({ provider = ACTIVE_LLM_PROVIDER }: { provider?: string }) {
  if (provider === "anthropic") {
    return (
      <>
        <li>
          The AI reading step sends the masked copy of your message, never the original, to
          Anthropic, which runs the Claude Haiku 5.5 model. It only reads facts such as the company
          and any payment; fixed rules, not the AI, decide the risk level.
        </li>
        <li>
          Anthropic says it does not use data sent through its API to train its models by default,
          and deletes it within 30 days unless the law or its usage policy requires longer.
        </li>
        <li>
          We spend only a small amount on AI each day. When that runs out, or the AI step fails,
          your report is made by the fixed rules alone and says so.
        </li>
      </>
    );
  }
  return (
    <li>
      The AI reading step currently runs on our own server with a built-in test component. Your
      text is not sent to an outside AI company. We will update this page before that changes.
    </li>
  );
}
