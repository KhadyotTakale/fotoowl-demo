import { Button, Icon } from "@/components/ui";

/** Appears after a correction, so it is always clear how to bring it into the album. */
export function UpdateBar({
  text,
  onUpdate,
}: {
  text: string;
  onUpdate: () => void;
}) {
  return (
    <div className="sticky bottom-5 z-20 mx-auto flex w-fit max-w-full animate-arrive flex-wrap items-center justify-center gap-x-5 gap-y-3 rounded-3xl border border-line bg-surface py-3 pr-3 pl-6 shadow-album">
      <p role="status">{text}</p>
      <Button kind="primary" onClick={onUpdate}>
        Update the album <Icon name="arrow" />
      </Button>
    </div>
  );
}
