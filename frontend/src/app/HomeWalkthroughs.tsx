import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Icon } from "@/components/Icon";
import { WalkthroughPlayer } from "@/components/VideoShowcase";
import { WALKTHROUGHS, type Walkthrough } from "@/content/videos";
import { useLocale } from "@/lib/locale";

const ILLUSTRATED_COVERS: Record<string, string> = {
  "file-complaint": "/desk/guide-file.webp",
  "track-and-confirm": "/desk/guide-confirm.webp",
  sahayak: "/desk/guide-sahayak.webp",
  "my-complaints": "/desk/guide-my-complaints.webp",
  officer: "/desk/guide-officer.webp",
};

export function HomeWalkthroughs() {
  const { t } = useLocale();
  const [selected, setSelected] = useState<Walkthrough | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (selected && dialog.current && !dialog.current.open) dialog.current.showModal();
  }, [selected]);

  return (
    <section className="desk-walkthroughs" id="guide" tabIndex={-1} aria-labelledby="home-videos-title">
      <div className="wrap">
        <div className="desk-walkthrough-heading">
          <div>
            <div className="eyebrow"><span className="dash" />{t("उपयोगकर्ता गाइड", "User guide")}</div>
            <h2 id="home-videos-title">{t("वीडियो देखकर सीखें", "Watch how it works")}</h2>
            <p>{t("शिकायत दर्ज करने, उसकी स्थिति देखने और समाधान पर जवाब देने के छोटे वीडियो।",
              "Short walkthroughs for filing a complaint, tracking progress and responding to a fix.")}</p>
          </div>
          <Link className="guide-link" to="/help">{t("लिखित गाइड पढ़ें", "Read the written guide")} <Icon name="arrow" /></Link>
        </div>
        <ul className="desk-video-previews">
          {WALKTHROUGHS.map((video) => {
            const cover = ILLUSTRATED_COVERS[video.id];
            return (
              <li key={video.id} data-audience={video.audience}>
                <button type="button" aria-haspopup="dialog" onClick={(event) => {
                  trigger.current = event.currentTarget;
                  setSelected(video);
                }}>
                  <span className="desk-video-cover" data-portrait={!cover && video.format === "portrait"}>
                    <img src={cover ?? video.poster} alt="" loading="lazy" decoding="async" />
                    <span className="desk-video-duration">{video.duration}</span>
                  </span>
                  <span className="desk-video-description">
                    <strong>{t(...video.title)}</strong>
                    <span>{t(...video.summary)}</span>
                    <span className="desk-video-action"><Icon name="play" />{t("वीडियो देखें", "Watch video")}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      </div>

      <dialog className="desk-video-dialog" aria-labelledby="desk-video-title" ref={dialog} onClose={() => {
        setSelected(null);
        trigger.current?.focus({ preventScroll: true });
      }}>
        {selected && <>
          <header className="desk-video-dialog-header">
            <h2 id="desk-video-title">{t(...selected.title)}</h2>
            <button type="button" onClick={() => dialog.current?.close()}>{t("बंद करें", "Close")}</button>
          </header>
          <WalkthroughPlayer key={selected.id} video={selected} transcriptHeading={t("वीडियो के चरण", "Steps in this video")} />
        </>}
      </dialog>
    </section>
  );
}
