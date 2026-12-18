import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation } from '@tanstack/react-query';
import {
  Stethoscope,
  Search,
  Sparkles,
  ShieldCheck,
  Pill,
  Utensils,
  Dumbbell,
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  UserRoundCheck,
  ArrowRight,
  HelpCircle,
  ExternalLink,
} from 'lucide-react';
import {
  api,
  ConditionDrugItem,
  DiseaseFollowUpQuestion,
  DiseaseTriagePayload,
  DiseaseTriageResult,
} from '@/lib/api';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { TagInput } from '@/components/ui/TagInput';
import { Badge } from '@/components/ui/Badge';
import { Alert, Skeleton, ErrorState } from '@/components/ui/Feedback';
import { Input } from '@/components/ui/Input';
import { Textarea } from '@/components/ui/Textarea';
import { cn } from '@/lib/utils';

export const DiseasePrediction: React.FC = () => {
  const navigate = useNavigate();

  const [symptoms, setSymptoms] = useState<string[]>([]);
  const [age, setAge] = useState('');
  const [sex, setSex] = useState('');
  const [durationDays, setDurationDays] = useState('');
  const [severity, setSeverity] = useState<'mild' | 'moderate' | 'severe'>('moderate');
  const [notes, setNotes] = useState('');

  // Dynamic follow-up state when < 3 symptoms (multi-select per question)
  const [followUpQuestions, setFollowUpQuestions] = useState<DiseaseFollowUpQuestion[]>([]);
  const [followUpAnswers, setFollowUpAnswers] = useState<Record<string, string[]>>({});

  const [diseaseSearchQuery, setDiseaseSearchQuery] = useState('');
  const [debouncedQuery, setDebouncedQuery] = useState('');
  const [expandedSections, setExpandedSections] = useState({
    precautions: true,
    medications: true,
    diet: true,
    workout: true,
  });

  // Fetch valid symptoms list for TagInput autocomplete
  const { data: symptomsData, isLoading: isLoadingSymptoms } = useQuery({
    queryKey: ['symptoms-list'],
    queryFn: () => api.getSymptoms(),
    staleTime: 1000 * 60 * 60,
  });

  // Debounce disease search input (450ms)
  useEffect(() => {
    const handler = setTimeout(() => {
      const trimmed = diseaseSearchQuery.trim();
      if (trimmed.length >= 3) {
        setDebouncedQuery(trimmed);
      } else if (trimmed.length === 0) {
        setDebouncedQuery('');
      }
    }, 450);
    return () => clearTimeout(handler);
  }, [diseaseSearchQuery]);

  // Query for disease direct search (supports all diseases)
  const {
    data: searchResults,
    isLoading: isSearchingDisease,
  } = useQuery({
    queryKey: ['disease-search', debouncedQuery],
    queryFn: () => api.searchDisease(debouncedQuery),
    enabled: debouncedQuery.length >= 2,
  });

  const followUpsMutation = useMutation({
    mutationFn: () =>
      api.getDiseaseFollowUps({
        symptoms,
        age: age ? Number(age) : null,
        sex,
        duration_days: durationDays ? Number(durationDays) : null,
      }),
    onSuccess: (res) => {
      setFollowUpQuestions(res.questions || []);
      setFollowUpAnswers({});
    },
  });

  const triageMutation = useMutation({
    mutationFn: (payload: DiseaseTriagePayload) => api.triageDisease(payload),
  });

  const isExclusiveOption = (opt: string) => {
    const low = opt.trim().toLowerCase();
    return (
      low === 'none' ||
      low === 'no' ||
      low === 'not sure' ||
      low.startsWith('none of')
    );
  };

  const toggleFollowUpOption = (questionId: string, opt: string) => {
    setFollowUpAnswers((prev) => {
      const current = prev[questionId] || [];
      if (current.includes(opt)) {
        return { ...prev, [questionId]: current.filter((item) => item !== opt) };
      }
      if (isExclusiveOption(opt)) {
        return { ...prev, [questionId]: [opt] };
      }
      const withoutExclusive = current.filter((item) => !isExclusiveOption(item));
      return { ...prev, [questionId]: [...withoutExclusive, opt] };
    });
  };

  const runTriage = () => {
    const serializedFollowUps: Record<string, string> = {};
    for (const [qId, selected] of Object.entries(followUpAnswers)) {
      if (selected.length > 0) {
        serializedFollowUps[qId] = selected.join(', ');
      }
    }
    triageMutation.mutate({
      symptoms,
      age: age ? Number(age) : null,
      sex,
      duration_days: durationDays !== '' ? Number(durationDays) : null,
      severity,
      follow_up_answers: serializedFollowUps,
      notes,
    });
  };

  const handlePredict = (e: React.FormEvent) => {
    e.preventDefault();
    if (symptoms.length === 0) return;

    // Trigger 2-3 follow-up questions first if fewer than 3 symptoms and none answered yet
    if (symptoms.length < 3 && followUpQuestions.length === 0) {
      followUpsMutation.mutate();
      return;
    }
    runTriage();
  };

  const toggleSection = (section: keyof typeof expandedSections) => {
    setExpandedSections((prev) => ({ ...prev, [section]: !prev[section] }));
  };

  const result: DiseaseTriageResult | undefined = triageMutation.data;

  const triageBadgeVariant = (level: 'low' | 'moderate' | 'high') => {
    if (level === 'high') return 'danger';
    if (level === 'moderate') return 'warning';
    return 'success';
  };

  const triageAlertVariant = (level: 'low' | 'moderate' | 'high') => {
    if (level === 'high') return 'danger';
    if (level === 'moderate') return 'warning';
    return 'success';
  };

  const goToFindDoctor = (specialist: string) => {
    const params = new URLSearchParams();
    if (specialist) params.set('specialization', specialist);
    if (symptoms.length > 0) params.set('symptoms', symptoms.join(','));
    navigate(`/doctors?${params.toString()}`);
  };

  const renderRecommendedDrugs = (drugs?: ConditionDrugItem[]) => {
    if (!drugs || drugs.length === 0) return null;
    return (
      <div className="rounded-xl border border-border bg-card p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Pill className="h-4 w-4 text-primary" />
            <h4 className="text-sm font-bold text-foreground">
              Recommended Medicines (From Drug Catalog)
            </h4>
          </div>
          <Badge variant="outline" className="text-[11px]">
            9,720-Medicine Reference
          </Badge>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          {drugs.map((drug, idx) => (
            <div
              key={`${drug.name}-${idx}`}
              className="rounded-lg border border-border/80 bg-muted/30 p-3 flex flex-col justify-between gap-2"
            >
              <div className="space-y-1">
                <div className="flex items-start justify-between gap-2">
                  <span className="text-xs sm:text-sm font-semibold text-foreground leading-snug">
                    {drug.name}
                  </span>
                  <Badge variant="secondary" className="text-[10px] shrink-0">
                    {drug.reason_category}
                  </Badge>
                </div>
                <p className="text-xs text-muted-foreground leading-relaxed line-clamp-2">
                  {drug.description}
                </p>
              </div>

              <div className="flex items-center justify-between gap-2 pt-1.5 border-t border-border/50 text-xs">
                <button
                  type="button"
                  onClick={() => navigate(`/drugs?medicine=${encodeURIComponent(drug.name)}`)}
                  className="font-medium text-primary hover:underline inline-flex items-center gap-1"
                >
                  <span>Alternatives</span>
                  <ArrowRight className="h-3 w-3" />
                </button>
                <a
                  href={drug.buy_link}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-muted-foreground hover:text-foreground inline-flex items-center gap-1"
                >
                  <span>View Info</span>
                  <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            </div>
          ))}
        </div>

        <p className="text-[11px] text-muted-foreground">
          Educational reference only — consult a licensed clinician or pharmacist before taking any medication.
        </p>
      </div>
    );
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8 space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <Badge variant="default" className="gap-1">
            <Stethoscope className="h-3.5 w-3.5" />
            Hybrid Clinical Triage
          </Badge>
          <Badge variant="outline">Groq Clinical LLM + RandomForest</Badge>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-foreground">
          Disease Prediction &amp; Clinical Triage
        </h1>
        <p className="mt-1 text-sm sm:text-base text-muted-foreground">
          Combines symptom analysis, duration, severity, and follow-up triage to filter sparse-input errors, stratify urgency, and connect you to the right specialist.
        </p>
      </div>

      {/* Prediction & Triage Intake Card */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-primary" />
            Check Symptoms &amp; Triage Context
          </CardTitle>
          <CardDescription>
            Enter at least 3 symptoms for direct evaluation, or start with 1–2 symptoms to answer targeted clinical follow-up questions.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handlePredict} className="space-y-5">
            <TagInput
              value={symptoms}
              onChange={(next) => {
                setSymptoms(next);
                setFollowUpQuestions([]);
              }}
              availableOptions={symptomsData?.results || []}
              placeholder={isLoadingSymptoms ? 'Loading symptoms list...' : 'e.g., fever, cough, headache...'}
              label="Selected Symptoms"
              helperText="Press Enter or comma to add. Tap any tag to remove."
            />

            {/* Quick symptom pills */}
            <div>
              <span className="text-xs text-muted-foreground block mb-2 font-medium">Common suggestions:</span>
              <div className="flex flex-wrap gap-1.5">
                {['high fever', 'headache', 'cough', 'fatigue', 'nausea', 'chest pain', 'skin rash', 'acidity'].map((suggest) => (
                  <button
                    key={suggest}
                    type="button"
                    onClick={() => {
                      if (!symptoms.includes(suggest)) {
                        setSymptoms([...symptoms, suggest]);
                        setFollowUpQuestions([]);
                      }
                    }}
                    className="touch-target inline-flex items-center px-3 py-1 rounded-full text-xs font-medium border border-border bg-muted/60 text-foreground hover:bg-primary/10 hover:border-primary/30 transition-colors"
                  >
                    + {suggest}
                  </button>
                ))}
              </div>
            </div>

            {/* Clinical Context: Age, Sex, Duration, Severity */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-1">
              <Input
                label="Age (Optional)"
                type="number"
                min="1"
                max="120"
                value={age}
                onChange={(e) => setAge(e.target.value)}
                placeholder="e.g., 32"
              />

              <div className="space-y-1.5">
                <label className="block text-sm font-medium text-foreground">Sex (Optional)</label>
                <select
                  value={sex}
                  onChange={(e) => setSex(e.target.value)}
                  className="flex h-12 w-full rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="">Prefer not to say</option>
                  <option value="female">Female</option>
                  <option value="male">Male</option>
                  <option value="other">Other</option>
                </select>
              </div>

              <Input
                label="Duration (Days)"
                type="number"
                min="0"
                max="365"
                value={durationDays}
                onChange={(e) => setDurationDays(e.target.value)}
                placeholder="e.g., 2"
              />

              <div className="space-y-1.5">
                <label className="block text-sm font-medium text-foreground">Severity</label>
                <div className="grid grid-cols-3 gap-1 h-12 rounded-lg border border-input bg-background p-1">
                  {(['mild', 'moderate', 'severe'] as const).map((lvl) => (
                    <button
                      key={lvl}
                      type="button"
                      onClick={() => setSeverity(lvl)}
                      className={cn(
                        'rounded-md text-xs font-semibold capitalize transition-colors',
                        severity === lvl
                          ? lvl === 'severe'
                            ? 'bg-destructive text-destructive-foreground'
                            : lvl === 'moderate'
                            ? 'bg-warning text-warning-foreground'
                            : 'bg-primary text-primary-foreground'
                          : 'text-muted-foreground hover:text-foreground'
                      )}
                    >
                      {lvl}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <Textarea
              label="Additional Notes (Optional)"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g., Started after travel, worse at night, or known allergies..."
              rows={2}
            />

            {/* Dynamic Follow-Up Questions Card (shown for < 3 symptoms) */}
            {followUpQuestions.length > 0 && (
              <div className="rounded-xl border border-primary/30 bg-primary/5 p-4 space-y-4 animate-fadeIn">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h4 className="text-sm font-bold text-foreground flex items-center gap-1.5">
                      <HelpCircle className="h-4 w-4 text-primary" />
                      Quick Clinical Follow-Up Questions
                    </h4>
                    <p className="text-xs text-muted-foreground">
                      Select one or more options that apply (tap again to deselect) to avoid sparse-input errors.
                    </p>
                  </div>
                </div>

                <div className="space-y-3">
                  {followUpQuestions.map((q) => {
                    const selectedList = followUpAnswers[q.id] || [];
                    return (
                      <div key={q.id} className="space-y-1.5">
                        <p className="text-xs sm:text-sm font-medium text-foreground">{q.question}</p>
                        <div className="flex flex-wrap gap-1.5">
                          {q.options.map((opt) => {
                            const selected = selectedList.includes(opt);
                            return (
                              <button
                                key={opt}
                                type="button"
                                onClick={() => toggleFollowUpOption(q.id, opt)}
                                className={cn(
                                  'px-3 py-1.5 rounded-full text-xs font-medium border transition-colors',
                                  selected
                                    ? 'border-primary bg-primary text-primary-foreground'
                                    : 'border-border bg-card text-foreground hover:border-primary/40'
                                )}
                              >
                                {opt}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button
                type="submit"
                disabled={symptoms.length === 0 || triageMutation.isPending || followUpsMutation.isPending}
                isLoading={triageMutation.isPending || followUpsMutation.isPending}
                className="w-full sm:w-auto"
                size="lg"
              >
                <Stethoscope className="mr-2 h-5 w-5" />
                {symptoms.length > 0 && symptoms.length < 3 && followUpQuestions.length === 0
                  ? 'Continue to Follow-Up Check'
                  : 'Run Clinical Triage & Predict'}
              </Button>

              {symptoms.length > 0 && symptoms.length < 3 && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={triageMutation.isPending}
                  onClick={runTriage}
                  className="text-xs text-muted-foreground"
                >
                  Skip follow-ups &amp; predict directly
                </Button>
              )}
            </div>
          </form>

          {/* Error State */}
          {(triageMutation.isError || followUpsMutation.isError) && (
            <div className="mt-6">
              <ErrorState
                title="Assessment Error"
                message={
                  ((triageMutation.error || followUpsMutation.error) as any)?.message ||
                  'Failed to assess symptoms.'
                }
                onRetry={runTriage}
              />
            </div>
          )}

          {/* Upgraded Hybrid Prediction & Triage Display */}
          {triageMutation.isSuccess && result && (
            <div className="mt-8 pt-6 border-t border-border space-y-6 animate-fadeIn">
              {/* Triage Severity Banner */}
              <Alert variant={triageAlertVariant(result.triage.level)} title={result.triage.label}>
                <p>{result.triage.reasoning}</p>
                {result.triage.red_flags.length > 0 && (
                  <div className="mt-2 pt-2 border-t border-current/15">
                    <span className="text-xs font-semibold flex items-center gap-1 mb-1">
                      <AlertTriangle className="h-3.5 w-3.5" />
                      Seek urgent care immediately if you notice:
                    </span>
                    <ul className="list-disc pl-5 text-xs space-y-0.5">
                      {result.triage.red_flags.map((rf, i) => (
                        <li key={i}>{rf}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </Alert>

              {/* Top Result Card */}
              <div className="rounded-xl border border-primary/30 bg-primary/5 p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold uppercase tracking-wider text-primary">
                    Primary Clinical Assessment
                  </span>
                  <Badge variant={triageBadgeVariant(result.triage.level)}>
                    {result.triage.label}
                  </Badge>
                </div>

                <div>
                  <h3 className="text-2xl font-bold text-foreground">{result.predicted_disease}</h3>
                  <p className="mt-2 text-sm text-foreground/90 leading-relaxed">{result.description}</p>
                </div>

                {/* Pipeline Engine Status Badges */}
                <div className="flex flex-wrap gap-1.5 text-[11px]">
                  <Badge variant={result.pipeline_sources.groq_llm ? 'success' : 'outline'}>
                    Groq Clinical LLM: {result.pipeline_sources.groq_llm ? 'Active' : 'Fallback'}
                  </Badge>
                  <Badge variant={result.pipeline_sources.random_forest_baseline ? 'success' : 'outline'}>
                    RandomForest Baseline: {result.pipeline_sources.random_forest_baseline ? 'Evaluated' : 'Skipped'}
                  </Badge>
                </div>

                {/* Differential Confidence Bars */}
                {result.confidence_scores && result.confidence_scores.length > 0 && (
                  <div className="pt-4 border-t border-primary/20 space-y-2.5">
                    <span className="text-xs font-semibold text-muted-foreground uppercase tracking-wider block">
                      Ranked Clinical Differentials
                    </span>
                    <div className="space-y-3">
                      {result.confidence_scores.slice(0, 4).map((item, idx) => (
                        <div key={idx} className="space-y-1">
                          <div className="flex justify-between text-xs font-medium">
                            <span className="text-foreground font-semibold">{item.disease}</span>
                            <span className="text-primary font-semibold">{item.confidence}%</span>
                          </div>
                          <div className="w-full h-2 rounded-full bg-muted/60 overflow-hidden">
                            <div
                              className="h-full bg-primary transition-all duration-500 rounded-full"
                              style={{ width: `${Math.min(item.confidence, 100)}%` }}
                            />
                          </div>
                          {item.reasoning && (
                            <p className="text-[11px] text-muted-foreground">{item.reasoning}</p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Direct Connect to Find Doctor */}
              <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <UserRoundCheck className="h-5 w-5 text-emerald-500" />
                    <span className="text-sm font-bold text-foreground">
                      Recommended Specialist: {result.recommended_specialist}
                    </span>
                  </div>
                  <p className="text-xs text-muted-foreground">{result.specialist_reason}</p>
                </div>
                <Button
                  type="button"
                  onClick={() => goToFindDoctor(result.recommended_specialist)}
                  className="gap-2 shrink-0"
                >
                  <span>Find {result.recommended_specialist} Near Me</span>
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </div>

              {/* Actionable Guidance Grid */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Precautions */}
                <Card>
                  <CardHeader className="py-3 px-4 cursor-pointer" onClick={() => toggleSection('precautions')}>
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <ShieldCheck className="h-4 w-4 text-primary" />
                        <CardTitle className="text-base">Precautions</CardTitle>
                      </div>
                      {expandedSections.precautions ? (
                        <ChevronUp className="h-4 w-4 text-muted-foreground" />
                      ) : (
                        <ChevronDown className="h-4 w-4 text-muted-foreground" />
                      )}
                    </div>
                  </CardHeader>
                  {expandedSections.precautions && (
                    <CardContent className="px-4 pb-4 pt-0">
                      <ul className="space-y-1.5 text-sm">
                        {result.precautions.map((p, i) => (
                          <li key={i} className="flex items-start gap-2">
                            <span className="text-primary font-bold">•</span>
                            <span>{p}</span>
                          </li>
                        ))}
                      </ul>
                    </CardContent>
                  )}
                </Card>

                {/* Medications */}
                <Card>
                  <CardHeader className="py-3 px-4 cursor-pointer" onClick={() => toggleSection('medications')}>
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <Pill className="h-4 w-4 text-primary" />
                        <CardTitle className="text-base">Typical Medications</CardTitle>
                      </div>
                      {expandedSections.medications ? (
                        <ChevronUp className="h-4 w-4 text-muted-foreground" />
                      ) : (
                        <ChevronDown className="h-4 w-4 text-muted-foreground" />
                      )}
                    </div>
                  </CardHeader>
                  {expandedSections.medications && (
                    <CardContent className="px-4 pb-4 pt-0">
                      <ul className="space-y-1.5 text-sm">
                        {result.medications.map((m, i) => (
                          <li key={i} className="flex items-start gap-2">
                            <span className="text-primary font-bold">•</span>
                            <span>{m}</span>
                          </li>
                        ))}
                      </ul>
                    </CardContent>
                  )}
                </Card>

                {/* Diet */}
                <Card>
                  <CardHeader className="py-3 px-4 cursor-pointer" onClick={() => toggleSection('diet')}>
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <Utensils className="h-4 w-4 text-primary" />
                        <CardTitle className="text-base">Recommended Diet</CardTitle>
                      </div>
                      {expandedSections.diet ? (
                        <ChevronUp className="h-4 w-4 text-muted-foreground" />
                      ) : (
                        <ChevronDown className="h-4 w-4 text-muted-foreground" />
                      )}
                    </div>
                  </CardHeader>
                  {expandedSections.diet && (
                    <CardContent className="px-4 pb-4 pt-0">
                      <ul className="space-y-1.5 text-sm">
                        {result.diet.map((d, i) => (
                          <li key={i} className="flex items-start gap-2">
                            <span className="text-primary font-bold">•</span>
                            <span>{d}</span>
                          </li>
                        ))}
                      </ul>
                    </CardContent>
                  )}
                </Card>

                {/* Exercises & Activity */}
                <Card>
                  <CardHeader className="py-3 px-4 cursor-pointer" onClick={() => toggleSection('workout')}>
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <Dumbbell className="h-4 w-4 text-primary" />
                        <CardTitle className="text-base">Recommended Exercises &amp; Rest</CardTitle>
                      </div>
                      {expandedSections.workout ? (
                        <ChevronUp className="h-4 w-4 text-muted-foreground" />
                      ) : (
                        <ChevronDown className="h-4 w-4 text-muted-foreground" />
                      )}
                    </div>
                  </CardHeader>
                  {expandedSections.workout && (
                    <CardContent className="px-4 pb-4 pt-0">
                      <ul className="space-y-1.5 text-sm">
                        {result.workout.map((w, i) => (
                          <li key={i} className="flex items-start gap-2">
                            <span className="text-primary font-bold">•</span>
                            <span>{w}</span>
                          </li>
                        ))}
                      </ul>
                    </CardContent>
                  )}
                </Card>
              </div>

              {/* Recommended Named Medicines from Drug Catalog */}
              {renderRecommendedDrugs(result.recommended_drugs)}

              <p className="text-xs text-muted-foreground text-center">{result.clinical_disclaimer}</p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Separate Universal Disease Search Section */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Search className="h-5 w-5 text-primary" />
            Search Disease Information (All Conditions)
          </CardTitle>
          <CardDescription>
            Search any disease or medical condition (verified clinical database + AI medical encyclopedia) for symptoms, precautions, medications, diet, exercises, red flags, and specialist guidance.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (diseaseSearchQuery.trim().length >= 2) {
                setDebouncedQuery(diseaseSearchQuery.trim());
              }
            }}
            className="flex flex-col sm:flex-row gap-2.5"
          >
            <div className="flex-1">
              <Input
                value={diseaseSearchQuery}
                onChange={(e) => setDiseaseSearchQuery(e.target.value)}
                placeholder="Search any disease (e.g., Diabetes, PCOS, Anemia, Kidney Stone, Sciatica, Asthma)..."
                aria-label="Search disease name"
              />
            </div>
            <Button
              type="submit"
              disabled={diseaseSearchQuery.trim().length < 2 || isSearchingDisease}
              isLoading={isSearchingDisease}
              className="gap-2 shrink-0"
            >
              <Search className="h-4 w-4" />
              Search Disease
            </Button>
          </form>

          {/* Popular Conditions Quick Chips */}
          <div>
            <span className="text-xs text-muted-foreground block mb-2 font-medium">
              Popular searches:
            </span>
            <div className="flex flex-wrap gap-1.5">
              {[
                'Diabetes',
                'Hypertension',
                'PCOS',
                'Anemia',
                'Bronchial Asthma',
                'Migraine',
                'Kidney Stone',
                'Hypothyroidism',
                'Eczema',
                'Bronchitis',
              ].map((cond) => (
                <button
                  key={cond}
                  type="button"
                  onClick={() => {
                    setDiseaseSearchQuery(cond);
                    setDebouncedQuery(cond);
                  }}
                  className={cn(
                    'px-3 py-1 rounded-full text-xs font-medium border transition-colors',
                    debouncedQuery.toLowerCase() === cond.toLowerCase()
                      ? 'border-primary bg-primary/15 text-primary'
                      : 'border-border bg-muted/50 text-foreground hover:bg-primary/10 hover:border-primary/30'
                  )}
                >
                  {cond}
                </button>
              ))}
            </div>
          </div>

          {isSearchingDisease && (
            <div className="space-y-3 pt-2">
              <Skeleton className="h-24 w-full" />
              <Skeleton className="h-36 w-full" />
            </div>
          )}

          {searchResults && searchResults.results && searchResults.results.length > 0 && (
            <div className="space-y-5 pt-2">
              {searchResults.results.map((item, idx) => (
                <div
                  key={`${item.disease}-${idx}`}
                  className="rounded-xl border border-border bg-card p-5 space-y-4 shadow-sm animate-fadeIn"
                >
                  {/* Title + Source + Find Specialist */}
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-border/70">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h4 className="text-xl font-bold text-foreground">{item.disease}</h4>
                        <Badge variant={item.source === 'clinical_ai_reference' ? 'default' : 'outline'}>
                          {item.source === 'clinical_ai_reference'
                            ? 'AI Clinical Knowledge Base'
                            : 'Verified Database'}
                        </Badge>
                      </div>
                    </div>

                    {item.recommended_specialist && (
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        onClick={() => {
                          const params = new URLSearchParams();
                          params.set('specialization', item.recommended_specialist!);
                          if (item.common_symptoms?.length) {
                            params.set('symptoms', item.common_symptoms.slice(0, 4).join(','));
                          }
                          navigate(`/doctors?${params.toString()}`);
                        }}
                        className="gap-1.5 shrink-0"
                      >
                        <UserRoundCheck className="h-4 w-4 text-primary" />
                        <span>Find {item.recommended_specialist}</span>
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Button>
                    )}
                  </div>

                  {/* Description */}
                  <p className="text-sm text-foreground/90 leading-relaxed">{item.description}</p>

                  {/* Common Symptoms */}
                  {item.common_symptoms && item.common_symptoms.length > 0 && (
                    <div className="space-y-1.5">
                      <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground block">
                        Typical Symptoms
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {item.common_symptoms.map((sym, sIdx) => (
                          <Badge key={sIdx} variant="secondary" className="text-xs">
                            {sym}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Urgent Red Flags */}
                  {item.red_flags && item.red_flags.length > 0 && (
                    <Alert variant="warning" title="When to Seek Prompt Medical Care">
                      <ul className="list-disc pl-5 text-xs space-y-0.5">
                        {item.red_flags.map((rf, rIdx) => (
                          <li key={rIdx}>{rf}</li>
                        ))}
                      </ul>
                    </Alert>
                  )}

                  {/* Complete 4-Column Clinical Guidance */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                    {item.precautions && item.precautions.length > 0 && (
                      <div className="rounded-xl border border-border/80 bg-muted/25 p-3.5 space-y-1.5">
                        <div className="flex items-center gap-1.5 text-xs font-bold text-foreground">
                          <ShieldCheck className="h-4 w-4 text-primary" />
                          <span>Precautions</span>
                        </div>
                        <ul className="space-y-1 text-xs text-muted-foreground">
                          {item.precautions.map((p, i) => (
                            <li key={i} className="flex items-start gap-1.5">
                              <span className="text-primary font-bold">•</span>
                              <span>{p}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {item.medications && item.medications.length > 0 && (
                      <div className="rounded-xl border border-border/80 bg-muted/25 p-3.5 space-y-1.5">
                        <div className="flex items-center gap-1.5 text-xs font-bold text-foreground">
                          <Pill className="h-4 w-4 text-primary" />
                          <span>Typical Medications</span>
                        </div>
                        <ul className="space-y-1 text-xs text-muted-foreground">
                          {item.medications.map((m, i) => (
                            <li key={i} className="flex items-start gap-1.5">
                              <span className="text-primary font-bold">•</span>
                              <span>{m}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {item.diet && item.diet.length > 0 && (
                      <div className="rounded-xl border border-border/80 bg-muted/25 p-3.5 space-y-1.5">
                        <div className="flex items-center gap-1.5 text-xs font-bold text-foreground">
                          <Utensils className="h-4 w-4 text-primary" />
                          <span>Recommended Diet</span>
                        </div>
                        <ul className="space-y-1 text-xs text-muted-foreground">
                          {item.diet.map((d, i) => (
                            <li key={i} className="flex items-start gap-1.5">
                              <span className="text-primary font-bold">•</span>
                              <span>{d}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {item.workout && item.workout.length > 0 && (
                      <div className="rounded-xl border border-border/80 bg-muted/25 p-3.5 space-y-1.5">
                        <div className="flex items-center gap-1.5 text-xs font-bold text-foreground">
                          <Dumbbell className="h-4 w-4 text-primary" />
                          <span>Exercises &amp; Activity</span>
                        </div>
                        <ul className="space-y-1 text-xs text-muted-foreground">
                          {item.workout.map((w, i) => (
                            <li key={i} className="flex items-start gap-1.5">
                              <span className="text-primary font-bold">•</span>
                              <span>{w}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>

                  {renderRecommendedDrugs(item.recommended_drugs)}
                </div>
              ))}
            </div>
          )}

          {debouncedQuery.length >= 2 && searchResults?.results.length === 0 && !isSearchingDisease && (
            <Alert variant="warning" title="No matching medical condition found">
              No recognized medical condition matching &quot;{debouncedQuery}&quot; was found. Verify the spelling or try a broader condition name.
            </Alert>
          )}
        </CardContent>
      </Card>
    </div>
  );
};
