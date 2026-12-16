import { Badge, type BadgeTone } from "@/components/ui/Badge";

const TONES: Record<string, BadgeTone> = {
  "Strongly Recommended": "primary",
  Recommended: "info",
  "Consider with Reservations": "warning",
  "Not Recommended": "danger",
};

export default function RecommendationBadge({ recommendation }: { recommendation: string | null }) {
  if (!recommendation) return <Badge>No AI recommendation</Badge>;
  return <Badge tone={TONES[recommendation] ?? "neutral"}>{recommendation}</Badge>;
}
