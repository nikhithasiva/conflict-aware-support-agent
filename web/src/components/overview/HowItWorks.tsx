function Step({ children, note }: { children: string; note?: string }) {
  return (
    <li className="flow-step">
      <span>{children}</span>
      {note && <span className="muted small">{note}</span>}
    </li>
  );
}

function QuestionFlow() {
  return (
    <div className="card">
      <h3>When a customer asks a question</h3>
      <ol className="flow" aria-label="How a question is handled">
        <Step>A ticket arrives</Step>
        <Step>Find the relevant help articles</Step>
        <Step>Do they contradict each other?</Step>
        <li className="flow-branches">
          <ul aria-label="Possible endings">
            <li className="branch branch-pass">
              <strong>No:</strong> answer, citing the article
            </li>
            <li className="branch branch-wait">
              <strong>Yes:</strong> hand to a person, with both quotes
            </li>
            <li className="branch branch-wait">
              <strong>Nothing covers it:</strong> hand to a person
            </li>
          </ul>
        </li>
      </ol>
    </div>
  );
}

function ActionFlow() {
  return (
    <div className="card">
      <h3>When a customer wants something done</h3>
      <ol className="flow" aria-label="How a refund is handled">
        <Step>The customer asks</Step>
        <Step note="account, invoices, policy">The agent looks things up with tools</Step>
        <Step note="it cannot carry it out">It requests a refund</Step>
        <Step>A person approves or rejects</Step>
        <Step>Only after approval does it happen</Step>
      </ol>
    </div>
  );
}

export function HowItWorks(props: { productName: string; withActions: boolean }) {
  return (
    <section aria-labelledby="how-heading">
      <h2 id="how-heading">How it works</h2>
      <p className="muted">The customer support desk of {props.productName}, in two parts.</p>
      <QuestionFlow />
      {props.withActions && <ActionFlow />}
    </section>
  );
}
