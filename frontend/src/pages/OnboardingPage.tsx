import { GraduationCap } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { StudentProfileForm } from "@/components/profile/StudentProfileForm";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/features/auth/auth-context";

export function OnboardingPage() {
  const navigate = useNavigate();
  const { user } = useAuth();

  if (!user) return null;

  return (
    <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <Card className="shadow-md">
        <CardHeader className="space-y-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
            <GraduationCap className="h-5 w-5" aria-hidden="true" />
          </div>
          <CardTitle className="text-2xl">Complete your Growvia student onboarding</CardTitle>
          <CardDescription>
            Configure your college affiliation, skills you teach and learn, and availability so
            peers across India can connect with you.
          </CardDescription>
        </CardHeader>

        <CardContent>
          <StudentProfileForm
            user={user}
            submitLabel="Complete Profile & Enter Dashboard"
            markOnboardingCompleted
            guidedWizard
            onCompleted={() => navigate("/dashboard", { replace: true })}
          />
        </CardContent>
      </Card>
    </div>
  );
}
