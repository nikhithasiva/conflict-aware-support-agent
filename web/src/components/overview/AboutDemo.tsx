const REPOSITORY = "https://github.com/nikhithasiva/conflict-aware-support-agent";

export function AboutDemo({ productName }: { productName: string }) {
  return (
    <section className="about" aria-labelledby="about-heading">
      <h2 id="about-heading">About this demo</h2>
      <p>
        {productName} is a made-up invoicing product, and the contradictions in its help articles
        were planted on purpose. This page replays recorded results: no AI model runs while you
        browse.
      </p>
      <p>
        <a href={REPOSITORY}>Read the method and its limits in the project README</a>
      </p>
    </section>
  );
}
