import { Amphitheatre } from "./Amphitheatre";
import { Snow } from "./Snow";
import "../app/hero.css";

/** The opening: the question sits in the sky, the answer is set into the face of the wall. */
export function Hero() {
  return (
    <section className="hero hero-carved">
      <Amphitheatre className="hero-art" pins />
      <Snow className="hero-snow" />
      <div className="hero-stage">
        <div className="wrap">
          <h1 className="hl">
            <span className="hl-sky">Will snow be lying tomorrow?</span>
            <span className="hl-rock"><span className="rk-m">Ask the mountain,</span> <span className="rk-s">not just the sky.</span></span>
          </h1>
        </div>
      </div>
      <div className="wrap hero-foot">
        <p className="hero-lede">
          Maloti Earth is a research model that works out the chance of snow lying on the ground tomorrow morning across the Maloti-Drakensberg, in Lesotho and South Africa. It combines the weather forecast, the last satellite picture and the shape of the land, and is graded against what the satellites see next.
        </p>
        <a className="hero-down" href="#result">See the first scores<span aria-hidden="true">{"↓"}</span></a>
      </div>
    </section>
  );
}
