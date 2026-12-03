export function PageHeader({ title, description }: { title: string; description: string }) {
  return (
    <div className="mb-7">
      <h1 className="text-2xl font-semibold tracking-tight sm:text-[1.7rem]">{title}</h1>
      <p className="mt-1.5 max-w-2xl text-sm text-muted-foreground">{description}</p>
    </div>
  );
}
