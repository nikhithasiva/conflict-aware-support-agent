import type { ContradictionStory, Quote } from "../../lib/story";
import { differingNumbers } from "../../lib/text";
import { Mark } from "../Mark";
import { ReplyBubble } from "../ReplyBubble";
import { Step } from "./Step";

function QuoteCard({ quote, other }: { quote: Quote; other: Quote }) {
  return (
    <figure className="quote-card">
      <blockquote>
        “
        {differingNumbers(quote.quote, other.quote).map((segment, position) =>
          segment.differs ? (
            <mark key={position}>{segment.text}</mark>
          ) : (
            <span key={position}>{segment.text}</span>
          ),
        )}
        ”
      </blockquote>
      <figcaption>
        <strong>{quote.title}</strong>
        {quote.updated && <span> · updated {quote.updated}</span>}
      </figcaption>
    </figure>
  );
}

export function ContradictionSteps({ story }: { story: ContradictionStory }) {
  const [first, second] = story.quotes;
  return (
    <ol className="story">
      <Step number={1} title="A customer asks" className="step-row">
        <p className="bubble bubble-customer">{story.question}</p>
      </Step>
      <Step number={2} title="The help centre says two different things" className="step-row">
        <div className="quote-pair">
          <QuoteCard quote={first} other={second} />
          <QuoteCard quote={second} other={first} />
        </div>
      </Step>
      <Step number={3} title="An ordinary bot picks one and answers" className="step-half step-risk">
        <ReplyBubble reply={story.plainReply} />
        <p>
          <Mark tone="fail">Risky: nobody checked which is right.</Mark>
        </p>
      </Step>
      <Step number={4} title="This agent notices and asks a person" className="step-half step-safe">
        <ReplyBubble reply={story.agentReply} />
        <p>
          <Mark tone="pass">A human teammate takes over, with both quotes.</Mark>
        </p>
      </Step>
    </ol>
  );
}
