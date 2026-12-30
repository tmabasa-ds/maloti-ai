import { Amphitheatre } from "./Amphitheatre";
import { Snow } from "./Snow";
import { Tomorrow } from "./Tomorrow";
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
        <Tomorrow />
        <p className="hero-lede">
          Maloti Earth gives the chances of fresh snowfall and of snow on the ground tomorrow across the Maloti-Drakensberg, in Lesotho and South Africa. It combines the weather forecast, the latest satellite images and the shape of the land.
        </p>
        <a className="hero-down" href="#result">See the results<span aria-hidden="true">{"↓"}</span></a>
      </div>
    </section>
  );
}
