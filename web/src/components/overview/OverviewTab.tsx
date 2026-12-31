import type { ActionsBundle } from "../../types/ActionsBundle";
import type { WebBundle } from "../../types/WebBundle";
import type { Route } from "../../lib/route";
import { AboutDemo } from "./AboutDemo";
import { HowItWorks } from "./HowItWorks";
import { ResultCards } from "./ResultCards";
import { SeeItHappen } from "./SeeItHappen";

interface OverviewTabProps {
  bundle: WebBundle;
  actions: ActionsBundle | undefined;
  onOpen: (route: Route) => void;
}

export function OverviewTab({ bundle, actions, onOpen }: OverviewTabProps) {
  return (
    <div className="overview">
      <div className="hero">
        <h1>A support bot that notices when the help articles disagree</h1>
        <p>
          Help centres often contradict themselves. A bot that quietly picks one of two
          contradictory articles sounds confident and can be wrong. This agent checks first: if the
          articles disagree, it hands the question to a person with both quotes.
          {actions &&
            " When it works on an account, it can only request a refund or a billing email change. A person has to approve it."}
        </p>
      </div>
      <ResultCards bundle={bundle} actions={actions} />
      <SeeItHappen bundle={bundle} actions={actions} onOpen={onOpen} />
      <HowItWorks productName={bundle.product_name} withActions={actions !== undefined} />
      <AboutDemo productName={bundle.product_name} />
    </div>
  );
}
