import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2 } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { AvatarUploader } from "@/components/profile/AvatarUploader";
import { CollegeSelector } from "@/components/profile/CollegeSelector";
import { SkillSelector, type SelectedSkillDraft } from "@/components/profile/SkillSelector";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { useAuth } from "@/features/auth/auth-context";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type {
  CollegePublic,
  LearningFormat,
  ProfileVisibility,
  UserPublic,
} from "@/types/api";

const profileFormSchema = z.object({
  full_name: z.string().trim().min(2, "Full name must be at least 2 characters.").max(120),
  college_name: z.string().trim().min(2, "Select or enter your college name.").max(200),
  degree: z.string().trim().min(2, "Enter your degree (e.g., B.Tech, B.Des, MBA).").max(80),
  branch: z.string().trim().min(2, "Enter your department or branch.").max(100),
  current_academic_year: z.coerce
    .number()
    .int()
    .min(1, "Select academic year (1–6).")
    .max(6, "Select academic year (1–6)."),
  graduation_year: z.coerce
    .number()
    .int()
    .min(2020, "Enter a valid graduation year.")
    .max(2035, "Enter a valid graduation year."),
  city: z.string().trim().min(2, "Enter your city.").max(100),
  state: z.string().trim().min(2, "Enter your state.").max(100),
  preferred_language: z.string().trim().min(2, "Enter your preferred language.").max(64),
  bio: z.string().trim().max(1000).optional(),
  learning_goals: z.string().trim().max(1000).optional(),
  preferred_learning_format: z.enum([
    "one_on_one",
    "group_study",
    "project_based",
    "async_review",
    "flexible",
  ]),
  weekly_availability_hours: z.coerce.number().int().min(0).max(60),
  availability_notes: z.string().trim().max(300).optional(),
  profile_visibility: z.enum(["public", "campus_only", "private"]),
});

type ProfileFormValues = z.infer<typeof profileFormSchema>;

interface StudentProfileFormProps {
  user: UserPublic;
  submitLabel: string;
  markOnboardingCompleted?: boolean;
  onCompleted?: (updated: UserPublic) => void;
}

export function StudentProfileForm({
  user,
  submitLabel,
  markOnboardingCompleted = false,
  onCompleted,
}: StudentProfileFormProps) {
  const { setUser, refreshSession } = useAuth();
  const [avatarUrl, setAvatarUrl] = useState<string | null>(user.avatar_url);
  const [collegeId, setCollegeId] = useState<string | null>(user.college_id);
  const [skillError, setSkillError] = useState<string | null>(null);
  const [savedBanner, setSavedBanner] = useState<string | null>(null);

  const [selectedSkills, setSelectedSkills] = useState<SelectedSkillDraft[]>(() => [
    ...user.skills_offered.map((s) => ({
      skill_id: s.skill_id,
      skill_name: s.skill.name,
      direction: "teach" as const,
      proficiency: s.proficiency,
    })),
    ...user.skills_wanted.map((s) => ({
      skill_id: s.skill_id,
      skill_name: s.skill.name,
      direction: "learn" as const,
      proficiency: s.proficiency,
    })),
  ]);

  const form = useForm<ProfileFormValues>({
    resolver: zodResolver(profileFormSchema),
    defaultValues: {
      full_name: user.full_name,
      college_name: user.college_name || "",
      degree: user.degree || "",
      branch: user.branch || "",
      current_academic_year: user.current_academic_year || 2,
      graduation_year: user.graduation_year || 2027,
      city: user.city || "",
      state: user.state || "",
      preferred_language: user.preferred_language || "English",
      bio: user.bio || "",
      learning_goals: user.learning_goals || "",
      preferred_learning_format: (user.preferred_learning_format || "one_on_one") as LearningFormat,
      weekly_availability_hours: user.weekly_availability_hours ?? 4,
      availability_notes: user.availability_notes || "",
      profile_visibility: (user.profile_visibility || "public") as ProfileVisibility,
    },
  });

  const handleSelectCollege = (college: CollegePublic) => {
    setCollegeId(college.id);
    form.setValue("college_name", college.name, { shouldValidate: true });
    form.setValue("city", college.city, { shouldValidate: true });
    form.setValue("state", college.state, { shouldValidate: true });
  };

  const mutation = useMutation({
    mutationFn: async (vals: ProfileFormValues) => {
      setSkillError(null);
      setSavedBanner(null);

      await apiClient.put("/users/me/skills", {
        skills: selectedSkills.map((s) => ({
          skill_id: s.skill_id,
          direction: s.direction,
          proficiency: s.proficiency,
        })),
      });

      const res = await apiClient.patch<UserPublic>("/users/me", {
        full_name: vals.full_name,
        avatar_url: avatarUrl,
        college_id: collegeId,
        college_name: vals.college_name,
        degree: vals.degree,
        branch: vals.branch,
        current_academic_year: vals.current_academic_year,
        graduation_year: vals.graduation_year,
        city: vals.city,
        state: vals.state,
        preferred_language: vals.preferred_language,
        bio: vals.bio || null,
        learning_goals: vals.learning_goals || null,
        preferred_learning_format: vals.preferred_learning_format,
        weekly_availability_hours: vals.weekly_availability_hours,
        availability_notes: vals.availability_notes || null,
        profile_visibility: vals.profile_visibility,
        ...(markOnboardingCompleted ? { onboarding_completed: true } : {}),
      });
      return res.data;
    },
    onSuccess: async (updated) => {
      setUser(updated);
      await refreshSession();
      setSavedBanner("Profile and skills saved to PostgreSQL.");
      onCompleted?.(updated);
    },
  });

  const handleValidSubmit = (vals: ProfileFormValues) => {
    if (selectedSkills.length === 0) {
      setSkillError("Add at least one skill you can teach or want to learn.");
      return;
    }
    mutation.mutate(vals);
  };

  const apiError =
    skillError ||
    (mutation.error instanceof ApiClientError
      ? mutation.error.message
      : mutation.error
        ? "Unable to save profile details."
        : null);

  return (
    <form onSubmit={form.handleSubmit(handleValidSubmit)} noValidate className="space-y-8">
      {apiError && (
        <Alert variant="destructive">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{apiError}</span>
        </Alert>
      )}

      {savedBanner && (
        <Alert variant="success">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{savedBanner}</span>
        </Alert>
      )}

      {/* 1. Basic Identity & Profile Image */}
      <section className="space-y-4">
        <div>
          <h2 className="font-display text-lg font-bold text-navy-900">1. Student Identity</h2>
          <p className="text-xs text-slate-500">
            Your email ({user.email}) is kept private and never shown on your public profile.
          </p>
        </div>

        <AvatarUploader
          userId={user.id}
          fullName={user.full_name}
          value={avatarUrl}
          onChange={setAvatarUrl}
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="prof-fullname">Full name</Label>
            <Input id="prof-fullname" {...form.register("full_name")} />
            {form.formState.errors.full_name && (
              <p className="text-xs font-medium text-red-600">
                {form.formState.errors.full_name.message}
              </p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="prof-email">Email address (private)</Label>
            <Input id="prof-email" value={user.email} disabled className="bg-slate-50" />
          </div>
        </div>
      </section>

      <Separator />

      {/* 2. College & Academic Details */}
      <section className="space-y-4">
        <div>
          <h2 className="font-display text-lg font-bold text-navy-900">
            2. College & Academic Details
          </h2>
          <p className="text-xs text-slate-500">
            Search verified Indian colleges or submit a manual request if yours isn’t listed yet.
          </p>
        </div>

        <CollegeSelector
          selectedCollegeId={collegeId}
          selectedCollegeName={form.watch("college_name") || null}
          onSelect={handleSelectCollege}
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="prof-college-name">Selected / Entered College Name</Label>
            <Input
              id="prof-college-name"
              placeholder="Select from above or enter official college name"
              {...form.register("college_name")}
              onChange={(e) => {
                setCollegeId(null);
                form.setValue("college_name", e.target.value, { shouldValidate: true });
              }}
            />
            {form.formState.errors.college_name && (
              <p className="text-xs font-medium text-red-600">
                {form.formState.errors.college_name.message}
              </p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="prof-degree">Degree</Label>
            <Input id="prof-degree" placeholder="e.g., B.Tech, B.Des, MBA" {...form.register("degree")} />
            {form.formState.errors.degree && (
              <p className="text-xs font-medium text-red-600">
                {form.formState.errors.degree.message}
              </p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="prof-branch">Department / Branch</Label>
            <Input
              id="prof-branch"
              placeholder="e.g., Computer Science"
              {...form.register("branch")}
            />
            {form.formState.errors.branch && (
              <p className="text-xs font-medium text-red-600">
                {form.formState.errors.branch.message}
              </p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="prof-acad-year">Current Academic Year (1–6)</Label>
            <Input
              id="prof-acad-year"
              type="number"
              min={1}
              max={6}
              {...form.register("current_academic_year")}
            />
            {form.formState.errors.current_academic_year && (
              <p className="text-xs font-medium text-red-600">
                {form.formState.errors.current_academic_year.message}
              </p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="prof-grad-year">Graduation Year</Label>
            <Input
              id="prof-grad-year"
              type="number"
              min={2020}
              max={2035}
              {...form.register("graduation_year")}
            />
            {form.formState.errors.graduation_year && (
              <p className="text-xs font-medium text-red-600">
                {form.formState.errors.graduation_year.message}
              </p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="prof-city">City</Label>
            <Input id="prof-city" placeholder="Chennai" {...form.register("city")} />
            {form.formState.errors.city && (
              <p className="text-xs font-medium text-red-600">
                {form.formState.errors.city.message}
              </p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="prof-state">State</Label>
            <Input id="prof-state" placeholder="Tamil Nadu" {...form.register("state")} />
            {form.formState.errors.state && (
              <p className="text-xs font-medium text-red-600">
                {form.formState.errors.state.message}
              </p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="prof-lang">Preferred Language</Label>
            <Input id="prof-lang" placeholder="English" {...form.register("preferred_language")} />
            {form.formState.errors.preferred_language && (
              <p className="text-xs font-medium text-red-600">
                {form.formState.errors.preferred_language.message}
              </p>
            )}
          </div>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="prof-bio">Short biography</Label>
          <textarea
            id="prof-bio"
            rows={3}
            placeholder="Share your background, projects, and what excites you..."
            className="flex w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-navy-900 placeholder:text-slate-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
            {...form.register("bio")}
          />
        </div>
      </section>

      <Separator />

      {/* 3. Skills Configuration */}
      <section className="space-y-4">
        <div>
          <h2 className="font-display text-lg font-bold text-navy-900">
            3. Skills You Teach & Want to Learn
          </h2>
          <p className="text-xs text-slate-500">
            Add multiple skills with your proficiency level (Beginner, Intermediate, Advanced).
          </p>
        </div>

        <SkillSelector selected={selectedSkills} onChange={setSelectedSkills} />
      </section>

      <Separator />

      {/* 4. Learning Goals, Availability & Visibility */}
      <section className="space-y-4">
        <div>
          <h2 className="font-display text-lg font-bold text-navy-900">
            4. Learning Preferences, Availability & Visibility
          </h2>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="prof-goals">Learning goals</Label>
          <textarea
            id="prof-goals"
            rows={2}
            placeholder="What skills or career milestones do you want to achieve this semester?"
            className="flex w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-navy-900 placeholder:text-slate-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
            {...form.register("learning_goals")}
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-1.5">
            <Label htmlFor="prof-format">Preferred learning format</Label>
            <select
              id="prof-format"
              {...form.register("preferred_learning_format")}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="one_on_one">1:1 Peer Mentoring</option>
              <option value="group_study">Group Study Circle</option>
              <option value="project_based">Project-Based Sprint</option>
              <option value="async_review">Async Code / Design Review</option>
              <option value="flexible">Flexible</option>
            </select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="prof-hours">Weekly availability (hours)</Label>
            <Input
              id="prof-hours"
              type="number"
              min={0}
              max={60}
              {...form.register("weekly_availability_hours")}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="prof-visibility">Profile visibility</Label>
            <select
              id="prof-visibility"
              {...form.register("profile_visibility")}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="public">Public (All India)</option>
              <option value="campus_only">Same College Only</option>
              <option value="private">Private (Only Me)</option>
            </select>
          </div>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="prof-avail-notes">Availability schedule notes (optional)</Label>
          <Input
            id="prof-avail-notes"
            placeholder="e.g., Weekdays after 7 PM IST, Saturday mornings"
            {...form.register("availability_notes")}
          />
        </div>
      </section>

      <Button type="submit" size="lg" className="w-full" disabled={mutation.isPending}>
        {mutation.isPending ? "Saving..." : submitLabel}
      </Button>
    </form>
  );
}
