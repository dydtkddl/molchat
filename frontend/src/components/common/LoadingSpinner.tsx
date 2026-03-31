export default function LoadingSpinner({ size = "md", label }: { size?: "sm" | "md" | "lg"; label?: string }) {
  const sz = { sm: "h-4 w-4", md: "h-6 w-6", lg: "h-10 w-10" }[size];
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-8">
      <div className={`${sz} animate-spin rounded-full border-2 border-navy-200 border-t-navy-600`} />
      {label && <p className="text-sm text-navy-500">{label}</p>}
    </div>
  );
}
