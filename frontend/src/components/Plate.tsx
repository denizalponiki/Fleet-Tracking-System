import { Children, Fragment, type ReactNode } from 'react';

const SIZES = {
  xs: { frame: 'rounded-[3px] border text-[11px] leading-[17px] tracking-wide', band: 'w-1.5', text: 'px-1' },
  sm: { frame: 'rounded border-[1.5px] text-sm leading-6 tracking-wider', band: 'w-2', text: 'px-2' },
  md: {
    frame: 'rounded-md border-2 text-xl leading-8 tracking-wider',
    band: 'px-1.5 pb-1 text-[11px] leading-none tracking-normal before:content-["TR"]',
    text: 'px-2.5',
  },
} as const;

/** A number plate that looks like one: blue country band, black frame. Only the options of a list box stay plain text. `wrap` is for very narrow places. */
export function Plate({ children, size = 'sm', wrap = false }: { children: string; size?: keyof typeof SIZES; wrap?: boolean }) {
  const { frame, band, text } = SIZES[size];
  return (
    <span className={`inline-flex max-w-full overflow-hidden ${wrap ? '' : 'shrink-0 whitespace-nowrap'} border-slate-900 bg-white align-middle font-bold text-slate-900 ${frame}`}>
      <span aria-hidden="true" className={`flex select-none items-end bg-[#003DA5] text-white ${band}`} />
      <span className={text}>{children}</span>
    </span>
  );
}

/** The `Plate` format of docs/openapi.yaml, inside a sentence. */
const PLATE = /\b((?:0[1-9]|[1-7]\d|8[01]) [A-Z]{1,3} \d{2,4})\b/;

/** Text in which every plate is drawn as a plate, also in the sentences the server writes. Elements are left as they are. */
export function PlateText({ children, size = 'xs' }: { children: ReactNode; size?: keyof typeof SIZES }) {
  return Children.map(children, (child) =>
    typeof child === 'string'
      ? // split() with one group: text at the even places, plates at the odd ones.
        child.split(PLATE).map((part, i) => (i % 2 ? <Plate key={i} size={size}>{part}</Plate> : <Fragment key={i}>{part}</Fragment>))
      : child,
  );
}
