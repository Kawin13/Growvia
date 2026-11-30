import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Plus, X } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { apiClient } from "@/lib/api-client";
import type {
  SkillCategoryPublic,
  SkillDirection,
  SkillProficiency,
  SkillPublic,
} from "@/types/api";

export interface SelectedSkillDraft {
  skill_id: string;
  skill_name: string;
  direction: SkillDirection;
  proficiency: SkillProficiency;
}

interface SkillSelectorProps {
  selected: SelectedSkillDraft[];
  onChange: (next: SelectedSkillDraft[]) => void;
}

export function SkillSelector({ selected, onChange }: SkillSelectorProps) {
  const [query, setQuery] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [direction, setDirection] = useState<SkillDirection>("teach");
  const [proficiency, setProficiency] = useState<SkillProficiency>("intermediate");
  const [chosenSkillId, setChosenSkillId] = useState("");

  const categoriesQuery = useQuery({
    queryKey: ["skills", "categories"],
    queryFn: async () => {
      const res = await apiClient.get<SkillCategoryPublic[]>("/skills/categories");
      return res.data;
    },
  });

  const skillsQuery = useQuery({
    queryKey: ["skills", "catalog", query, categoryId],
    queryFn: async () => {
      const params: Record<string, string> = {};
      if (query.trim()) params.q = query.trim();
      if (categoryId) params.category_id = categoryId;
      const res = await apiClient.get<SkillPublic[]>("/skills", {
        params: Object.keys(params).length > 0 ? params : undefined,
      });
      return res.data;
    },
  });

  const handleAdd = () => {
    const skill = skillsQuery.data?.find((s) => s.id === chosenSkillId);
    if (!skill) return;

    const filtered = selected.filter(
      (item) => !(item.skill_id === skill.id && item.direction === direction)
    );
    onChange([
      ...filtered,
      {
        skill_id: skill.id,
        skill_name: skill.name,
        direction,
        proficiency,
      },
    ]);
    setChosenSkillId("");
  };

  const handleRemove = (skillId: string, dir: SkillDirection) => {
    onChange(selected.filter((item) => !(item.skill_id === skillId && item.direction === dir)));
  };

  const teachSkills = selected.filter((s) => s.direction === "teach");
  const learnSkills = selected.filter((s) => s.direction === "learn");

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-3">
        <div className="grid gap-3 sm:grid-cols-4">
          <div className="space-y-1">
            <Label htmlFor="skill-category-filter">Category</Label>
            <select
              id="skill-category-filter"
              value={categoryId}
              onChange={(e) => {
                setCategoryId(e.target.value);
                setChosenSkillId("");
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="">All Categories</option>
              {categoriesQuery.data?.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="skill-search-filter">Filter skills</Label>
            <Input
              id="skill-search-filter"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search Python, Figma, DSA..."
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="skill-direction">Type</Label>
            <select
              id="skill-direction"
              value={direction}
              onChange={(e) => setDirection(e.target.value as SkillDirection)}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="teach">Can Teach</option>
              <option value="learn">Want to Learn</option>
            </select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="skill-proficiency">Proficiency</Label>
            <select
              id="skill-proficiency"
              value={proficiency}
              onChange={(e) => setProficiency(e.target.value as SkillProficiency)}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </div>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row">
          <select
            value={chosenSkillId}
            onChange={(e) => setChosenSkillId(e.target.value)}
            aria-label="Select a skill to add"
            className="h-10 flex-1 rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900"
          >
            <option value="">Choose a skill...</option>
            {skillsQuery.data?.map((skill) => (
              <option key={skill.id} value={skill.id}>
                {skill.name} ({skill.category.replace("_", " ")})
              </option>
            ))}
          </select>
          <Button type="button" variant="navy" onClick={handleAdd} disabled={!chosenSkillId}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            Add Skill
          </Button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-2.5">
          <p className="text-xs font-bold uppercase tracking-wider text-emerald-700">
            Skills I Can Teach ({teachSkills.length})
          </p>
          {teachSkills.length === 0 ? (
            <p className="text-xs text-slate-500">No teaching skills added yet.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {teachSkills.map((item) => (
                <Badge key={`teach-${item.skill_id}`} className="pr-1.5 py-1">
                  <span>
                    {item.skill_name} · <span className="capitalize">{item.proficiency}</span>
                  </span>
                  <button
                    type="button"
                    aria-label={`Remove ${item.skill_name} from teach skills`}
                    onClick={() => handleRemove(item.skill_id, "teach")}
                    className="ml-1 rounded-full p-0.5 hover:bg-emerald-200/70 cursor-pointer"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-2.5">
          <p className="text-xs font-bold uppercase tracking-wider text-navy-800">
            Skills I Want to Learn ({learnSkills.length})
          </p>
          {learnSkills.length === 0 ? (
            <p className="text-xs text-slate-500">No learning skills added yet.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {learnSkills.map((item) => (
                <Badge key={`learn-${item.skill_id}`} variant="outline" className="pr-1.5 py-1">
                  <span>
                    {item.skill_name} · <span className="capitalize">{item.proficiency}</span>
                  </span>
                  <button
                    type="button"
                    aria-label={`Remove ${item.skill_name} from learn skills`}
                    onClick={() => handleRemove(item.skill_id, "learn")}
                    className="ml-1 rounded-full p-0.5 hover:bg-slate-200 cursor-pointer"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
