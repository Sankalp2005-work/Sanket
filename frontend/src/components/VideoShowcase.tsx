import { useEffect, useRef, useState } from "react";
import { WALKTHROUGHS, type Walkthrough } from "@/content/videos";
import { useLocale } from "@/lib/locale";
import { Icon } from "./Icon";
import "./VideoShowcase.css";

/**
 * Walkthrough player with a chapter list and a text transcript. The video only downloads when
 * the viewer presses play (preload="none"), so a slow connection pays for the poster image only.
 */
export function VideoShowcase({ audience, initialId }: { audience?: Walkthrough["audience"]; initialId?: string }) {
  const { t } = useLocale();
  const videos = audience ? WALKTHROUGHS.filter((video) => video.audience === audience) : WALKTHROUGHS;
  const [currentId, setCurrentId] = useState(initialId ?? videos[0]?.id);
  const [failed, setFailed] = useState(false);
  const player = useRef<HTMLVideoElement>(null);
  const autoplayNext = useRef(false);
  const current = videos.find((video) => video.id === currentId) ?? videos[0];

  useEffect(() => {
    setFailed(false);
    const video = player.current;
    if (video && autoplayNext.current) {
      autoplayNext.current = false;
      video.load();
      void video.play().catch(() => {});
    }
  }, [currentId]);

  if (!current) return null;
  const choose = (id: string) => {
    if (id === currentId) return;
    autoplayNext.current = true;
    setCurrentId(id);
  };

  return (
    <div className="video-showcase">
      <div className="video-stage">
        <div className="video-frame">
          <video
            key={current.id}
            ref={player}
            controls
            playsInline
            preload="none"
            poster={current.poster}
            onError={() => setFailed(true)}
            aria-label={t(current.title[0], current.title[1])}
          >
            <source src={current.src} type="video/webm" onError={() => setFailed(true)} />
          </video>
        </div>
        {failed && (
          <p className="video-fallback" role="status">
            {t("यह वीडियो इस फ़ोन पर नहीं चल पाया। नीचे लिखे चरण वही बात बताते हैं।",
               "This video could not play on this device. The steps below say the same thing.")}
          </p>
        )}
        <div className="video-transcript">
          <h3>{t(current.title[0], current.title[1])}</h3>
          <ol>
            {current.steps.map(([hi, en]) => <li key={en}>{t(hi, en)}</li>)}
          </ol>
        </div>
      </div>

      <ul className="video-chapters" aria-label={t("वीडियो चुनें", "Choose a video")}>
        {videos.map((video, index) => {
          const active = video.id === current.id;
          return (
            <li key={video.id}>
              <button
                type="button"
                className="home-video-chapter"
                aria-current={active ? "true" : undefined}
                onClick={() => choose(video.id)}
              >
                <span className="video-chapter-thumb" style={{ backgroundImage: `url(${video.poster})` }} aria-hidden="true">
                  <span className="video-chapter-play"><Icon name="play" size={14} /></span>
                </span>
                <span className="video-chapter-text">
                  <span className="video-chapter-kicker">
                    {String(index + 1).padStart(2, "0")} · {video.audience === "officer" ? t("अधिकारी", "Officers") : t("नागरिक", "Citizens")} · {video.duration}
                  </span>
                  <strong>{t(video.title[0], video.title[1])}</strong>
                  <span className="video-chapter-summary">{t(video.summary[0], video.summary[1])}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
