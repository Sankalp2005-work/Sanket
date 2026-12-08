import { useState } from "react";
import { Button } from "@/components/Button";
import { Icon } from "@/components/Icon";
import { useLocale } from "@/lib/locale";
import { getSavedTickets, updateSavedTickets } from "@/lib/saved-tickets";

export function SaveTicketButton({ ticket }: { ticket: string }) {
  const { t } = useLocale();
  const [saved, setSaved] = useState(() => getSavedTickets().includes(ticket));
  const [failed, setFailed] = useState(false);
  return (
    <>
      <Button size="sm" variant="secondary" aria-pressed={saved} onClick={() => {
        setFailed(false);
        try {
          updateSavedTickets(ticket, !saved);
          setSaved(!saved);
        } catch {
          setFailed(true);
        }
      }}>
        <Icon name={saved ? "check" : "ticket"} size={16} />
        {saved ? t("इस डिवाइस पर सेव है", "Saved on this device") : t("इस डिवाइस पर सेव करें", "Save on this device")}
      </Button>
      {failed && <p role="status">{t("ब्राउज़र में सेव नहीं हो सका। टिकट नंबर लिख लें।", "Couldn't save in this browser. Keep a copy of the ticket number.")}</p>}
    </>
  );
}
