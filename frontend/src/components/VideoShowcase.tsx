import { useEffect, useRef, useState } from "react";
import { WALKTHROUGHS, type Walkthrough } from "@/content/videos";
import { useLocale } from "@/lib/locale";
import { Icon } from "./Icon";
import "./VideoShowcase.css";

export function WalkthroughPlayer({ video, transcriptHeading }: { video: Walkthrough; transcriptHeading?: string }) {
  const { t, locale } = useLocale();
  const [failed, setFailed] = useState(false);
  const player = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (!player.current || !video.format) return;
    for (const track of Array.from(player.current.textTracks)) {
      track.mode = track.language === locale ? "showing" : "disabled";
    }
  }, [video.format, locale]);

  return (
    <div className="video-stage">
      <div className={`video-frame${video.format === "portrait" ? " video-frame--portrait" : ""}`}>
        <video ref={player} controls playsInline preload="none" poster={video.poster}
          onError={() => setFailed(true)} aria-label={t(...video.title)}>
          <source src={video.src} type="video/webm" onError={() => setFailed(true)} />
          {video.format && ["hi", "en"].map((lang) => <track key={lang} kind="captions" srcLang={lang}
            label={lang === "hi" ? "हिन्दी" : "English"} src={`/videos/${video.id}.${lang}.vtt`} default={lang === locale} />)}
        </video>
      </div>
      {failed && (
        <p className="video-fallback" role="status">
          {t("इस डिवाइस पर वीडियो नहीं चल पाया। आप लिखे हुए चरण पढ़ सकते हैं।",
            "This video could not play on this device. You can read the written steps.")}
        </p>
      )}
      <div className="video-transcript">
        <h3>{transcriptHeading ?? t(...video.title)}</h3>
        <ol>
          {video.steps.map(([hi, en]) => <li key={en}>{t(hi, en)}</li>)}
        </ol>
      </div>
    </div>
  );
}

/** Walkthrough player with a chapter list. Videos are loaded on demand. */
export function VideoShowcase({ audience, initialId }: { audience?: Walkthrough["audience"]; initialId?: string }) {
  const { t } = useLocale();
  const videos = audience ? WALKTHROUGHS.filter((video) => video.audience === audience) : WALKTHROUGHS;
  const [currentId, setCurrentId] = useState(initialId ?? videos[0]?.id);
  const current = videos.find((video) => video.id === currentId) ?? videos[0];

  if (!current) return null;
  return (
    <div className="video-showcase">
      <WalkthroughPlayer key={current.id} video={current} />

      <ul className="video-chapters" aria-label={t("वीडियो चुनें", "Choose a video")}>
        {videos.map((video) => {
          const active = video.id === current.id;
          return (
            <li key={video.id}>
              <button
                type="button"
                className="home-video-chapter"
                aria-current={active ? "true" : undefined}
                onClick={() => setCurrentId(video.id)}
              >
                <span className="video-chapter-thumb" style={{ backgroundImage: `url(${video.poster})` }} aria-hidden="true">
                  <span className="video-chapter-play"><Icon name="play" size={14} /></span>
                </span>
                <span className="video-chapter-text">
                  <span className="video-chapter-kicker">
                    {video.duration}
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
