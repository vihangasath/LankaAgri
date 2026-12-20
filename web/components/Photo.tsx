import type { ImgHTMLAttributes } from "react";

/** Decorative photo. Plain <img> because the files are static, pre-sized and served from /public. */
export function Photo(props: Omit<ImgHTMLAttributes<HTMLImageElement>, "alt">) {
  // eslint-disable-next-line @next/next/no-img-element
  return <img alt="" loading="lazy" decoding="async" {...props} />;
}
