import React from "react";
import { cn } from "../../utils/cn";

export type SkeletonVariant = "text" | "circular" | "rectangular";

export interface SkeletonProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: SkeletonVariant;
}

const VARIANT_CLASSES: Record<SkeletonVariant, string> = {
  text: "h-4 w-full rounded-md",
  circular: "h-10 w-10 rounded-full",
  rectangular: "h-24 w-full rounded-xl",
};

export const Skeleton: React.FC<SkeletonProps> = ({
  variant = "rectangular",
  className,
  ...props
}) => (
  <div
    aria-hidden="true"
    className={cn(
      "animate-pulse bg-surface-muted",
      VARIANT_CLASSES[variant],
      className
    )}
    {...props}
  />
);
