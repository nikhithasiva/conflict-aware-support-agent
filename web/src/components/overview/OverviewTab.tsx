import type { ActionsBundle } from "../../types/ActionsBundle";
import type { WebBundle } from "../../types/WebBundle";
import type { Route } from "../../lib/route";
import { actionResult, answerResult } from "../../lib/sentences";
import { contradictionStory, refundStory } from "../../lib/story";
import { ContradictionSteps } from "./ContradictionSteps";
import { Part } from "./Part";
import { RefundSteps } from "./RefundSteps";

const REPOSITORY = "https://github.com/nikhithasiva/conflict-aware-support-agent";

interface OverviewTabProps {
  bundle: WebBundle;
  actions: ActionsBundle | undefined;
  onOpen: (route: Route) => void;
}

function Intro({ productName, hasStory }: { productName: string; hasStory: boolean }) {
  return (
    <div className="hero">
      <h1>A support AI that knows when to ask a person</h1>
      {hasStory ? (
        <p>Recorded examples from {productName}, a made-up invoicing product.</p>
      ) : (
        <p>
          Help centres often contradict themselves. This support agent for {productName}, a made-up
          invoicing product, checks first: if the articles disagree, a human support teammate takes
          over.
        </p>
      )}
    </div>
  );
}

export function OverviewTab({ bundle, actions, onOpen }: OverviewTabProps) {
  const contradiction = contradictionStory(bundle);
  const refund = actions && refundStory(actions);
  return (
    <div className="overview">
      <Intro productName={bundle.product_name} hasStory={contradiction !== undefined} />
      <Part
        id="part-answers"
        title="It notices when the help centre contradicts itself"
        results={answerResult(bundle)}
        honesty="Planted for this test; real contradictions are subtler."
        onMore={() => onOpen({ tab: "answers" })}
      >
        {contradiction && <ContradictionSteps story={contradiction} />}
      </Part>
      {actions && (
        <Part
          id="part-actions"
          title="It asks before it acts"
          results={actionResult(actions)}
          honesty="One person built the agent and its tests."
          onMore={() => onOpen({ tab: "actions" })}
        >
          {refund && <RefundSteps story={refund} />}
        </Part>
      )}
      <footer className="about">
        <p>
          <button type="button" className="link-button" onClick={() => onOpen({ tab: "results" })}>
            How it was tested and what limits these results
          </button>
        </p>
        <p className="muted small">
          Nothing runs while you browse. <a href={REPOSITORY}>Project README</a>
        </p>
      </footer>
    </div>
  );
}
