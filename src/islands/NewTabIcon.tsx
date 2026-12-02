/**
 * The shared new-tab notice for React islands (Story 2.5): the same markup as
 * src/components/ui/NewTabNotice.astro (an aria-hidden block "box + arrow" icon, plus screen-reader text
 * from `ui.opensInNewTab`). NewTabIcon.test.ts compares the two rendered outputs. Put it inside an
 * <a target="_blank" rel="noopener">.
 */
interface Props {
  label: string;
}

export default function NewTabIcon({ label }: Props) {
  return (
    <>
      <svg
        className="newtab"
        aria-hidden="true"
        focusable="false"
        width="12"
        height="12"
        viewBox="0 0 12 12"
        shapeRendering="crispEdges"
        fill="currentColor"
      >
        <path d="M0 2h6v2H2v6h6V6h2v6H0z" />
        <path d="M7 0h5v5h-2V3.4L6.7 6.7 5.3 5.3 8.6 2H7z" />
      </svg>
      <span className="sr-only">{` ${label}`}</span>
    </>
  );
}
