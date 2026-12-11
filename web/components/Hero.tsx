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
            <span className="hl-sky">Will there be snow tomorrow?</span>
            <span className="hl-rock"><span className="rk-m">Ask the mountain,</span> <span className="rk-s">not just the sky.</span></span>
          </h1>
        </div>
      </div>
      <div className="wrap hero-foot">
        <p className="hero-lede">
          Maloti Earth gives each site in the Maloti-Drakensberg, in Lesotho and South Africa, a chance of lying under snow tomorrow morning, worked out from the weather forecast and the shape of the land, then checks every one against what the satellites see.
        </p>
        <a className="hero-down" href="#result">See the result<span aria-hidden="true">{"↓"}</span></a>
      </div>
    </section>
  );
}
