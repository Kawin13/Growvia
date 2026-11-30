import { Settings2 } from "lucide-react";
import { Link } from "react-router-dom";

import { StudentProfileForm } from "@/components/profile/StudentProfileForm";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/features/auth/auth-context";

export function ProfileEditPage() {
  const { user } = useAuth();

  if (!user) return null;

  return (
    <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6 space-y-4">
      <div className="flex items-center justify-between">
        <Button variant="outline" size="sm" asChild>
          <Link to={`/u/${user.username}`}>View Public Profile</Link>
        </Button>
        <Button variant="ghost" size="sm" asChild>
          <Link to="/dashboard">Back to Dashboard</Link>
        </Button>
      </div>

      <Card className="shadow-md">
        <CardHeader className="space-y-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-navy-900 text-emerald-400">
            <Settings2 className="h-5 w-5" aria-hidden="true" />
          </div>
          <CardTitle className="text-2xl">Manage Your Profile</CardTitle>
          <CardDescription>
            Update your photo, skills, weekly availability, learning preferences, and visibility.
          </CardDescription>
        </CardHeader>

        <CardContent>
          <StudentProfileForm user={user} submitLabel="Save Profile Changes" />
        </CardContent>
      </Card>
    </div>
  );
}
