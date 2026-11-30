import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";

export function NotFoundPage() {
  return (
    <div className="mx-auto flex min-h-[60vh] max-w-lg flex-col items-center justify-center px-4 text-center">
      <p className="font-display text-sm font-bold uppercase tracking-widest text-emerald-700">
        404
      </p>
      <h1 className="mt-2 font-display text-3xl font-extrabold text-navy-900">Page not found</h1>
      <p className="mt-2 text-sm text-slate-600">
        The page you requested does not exist or has moved.
      </p>
      <Button asChild className="mt-6">
        <Link to="/">Return Home</Link>
      </Button>
    </div>
  );
}
