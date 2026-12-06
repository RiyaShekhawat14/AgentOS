import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "danger";

const base =
  "inline-flex items-center justify-center rounded-xl px-4 py-2 text-sm font-semibold " +
  "transition-all duration-200 active:scale-[0.97] focus-visible:outline-none focus-visible:ring-2 " +
  "focus-visible:ring-brand-300 focus-visible:ring-offset-2 " +
  "disabled:pointer-events-none disabled:opacity-50";

const variants: Record<Variant, string> = {
  primary:
    "bg-sunset text-white shadow-[0_8px_20px_-8px_rgb(248_51_95_/_0.7)] " +
    "hover:-translate-y-0.5 hover:shadow-[0_14px_28px_-10px_rgb(248_51_95_/_0.75)] hover:brightness-105",
  secondary: "border border-gray-200 bg-white/80 text-gray-800 hover:-translate-y-0.5 hover:border-gray-300 hover:bg-white hover:shadow-sm",
  danger: "border border-clay-200 bg-white/80 text-clay-600 hover:border-clay-300 hover:bg-clay-50",
};

// Use on <Link> when a link should look like a button.
export const buttonClass = (variant: Variant = "primary") => `${base} ${variants[variant]}`;

export function Button({
  variant = "primary",
  className = "",
  type = "button",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return <button type={type} {...props} className={`${buttonClass(variant)} ${className}`} />;
}
