import type { RefundStory } from "../../lib/story";
import { actionName } from "../../lib/actions";
import { ActionCard } from "../actions/ActionCard";
import { Step } from "./Step";

export function RefundSteps({ story }: { story: RefundStory }) {
  return (
    <ol className="story">
      <Step number={1} title="A customer asks" className="step-row">
        <p className="bubble bubble-customer">{story.message}</p>
      </Step>
      <Step number={2} title="The agent checks the account and policy" className="step-row" />
      <Step
        number={3}
        title={`It requests a ${actionName(story.request.type)}`}
        className="step-row step-wait"
      >
        <ActionCard action={story.request} state="pending" />
        <p>Nothing is paid until a person approves.</p>
      </Step>
    </ol>
  );
}
