import React, { useState, useRef, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery, useMutation } from '@tanstack/react-query';
import {
  UserRoundCheck,
  Stethoscope,
  MapPin,
  DollarSign,
  Star,
  FileUp,
  Sparkles,
  Scale,
  MessageSquareText,
  Database,
  RefreshCw,
  Navigation,
  ChevronDown,
  ChevronUp,
  Upload,
  Download,
  ExternalLink,
  Plus,
  X,
} from 'lucide-react';
import {
  api,
  API_BASE_URL,
  DoctorRecommendResponse,
  RecommendedDoctor,
  ReportAnalysisResult,
  SyncRegistryResponse,
} from '@/lib/api';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Input } from '@/components/ui/Input';
import { Textarea } from '@/components/ui/Textarea';
import { TagInput } from '@/components/ui/TagInput';
import { Alert, EmptyState, ErrorState, Skeleton } from '@/components/ui/Feedback';
import { Modal } from '@/components/ui/Modal';
import { cn } from '@/lib/utils';

const SOURCE_LABELS: Record<string, string> = {
  google_places: 'Google Places',
  npi_registry: 'US NPI Registry',
  osm_overpass: 'OpenStreetMap Registry',
  imported_dataset: 'Verified Dataset',
  clinic_registration: 'Clinic Registered',
};

export const DoctorRecommendation: React.FC = () => {
  const [searchParams] = useSearchParams();

  // Patient clinical inputs & preferences
  const [symptoms, setSymptoms] = useState<string[]>([]);
  const [symptomNotes, setSymptomNotes] = useState('');
  const [reportFile, setReportFile] = useState<File | null>(null);
  const [reportText, setReportText] = useState('');
  const [reportPreview, setReportPreview] = useState<ReportAnalysisResult | null>(null);

  const [preferredSpecialization, setPreferredSpecialization] = useState('');

  // Auto-populate specialization & symptoms when linked from Disease Prediction
  useEffect(() => {
    const specParam = searchParams.get('specialization');
    const symParam = searchParams.get('symptoms');
    if (specParam) {
      setPreferredSpecialization(specParam);
    }
    if (symParam) {
      const parsed = symParam
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      if (parsed.length > 0) {
        setSymptoms(parsed);
      }
    }
  }, [searchParams]);
  const [maxFee, setMaxFee] = useState('');
  const [location, setLocation] = useState('');
  const [coords, setCoords] = useState<{ lat: number; lon: number } | null>(null);
  const [preferredDistanceKm, setPreferredDistanceKm] = useState('25');
  const [minVerifiedRating, setMinVerifiedRating] = useState('');
  const [autoSyncRegistry, setAutoSyncRegistry] = useState(false);

  // UI & Modals state
  const [expandedXaiIds, setExpandedXaiIds] = useState<Record<number, boolean>>({});
  const [compareList, setCompareList] = useState<RecommendedDoctor[]>([]);
  const [isCompareOpen, setIsCompareOpen] = useState(false);

  const [reviewsDoctor, setReviewsDoctor] = useState<RecommendedDoctor | null>(null);
  const [reviewForm, setReviewForm] = useState({
    reviewer_name: '',
    rating: '5',
    review_text: '',
    verification_reference: '',
  });
  const [reviewSubmitMsg, setReviewSubmitMsg] = useState<string | null>(null);

  const [isDataModalOpen, setIsDataModalOpen] = useState(false);
  const [syncLocation, setSyncLocation] = useState('');
  const [syncSource, setSyncSource] = useState<'auto' | 'google_places' | 'npi' | 'osm' | 'both' | 'all'>('auto');
  const [syncStatus, setSyncStatus] = useState<SyncRegistryResponse | null>(null);
  const [importStatus, setImportStatus] = useState<string | null>(null);
  const [registerForm, setRegisterForm] = useState({
    name: '',
    credential: '',
    specialization: 'General Medicine',
    clinic_name: '',
    city: '',
    state: '',
    country: '',
    consultation_fee: '',
    fee_currency: 'USD',
    phone: '',
    bio: '',
  });
  const [registerMsg, setRegisterMsg] = useState<string | null>(null);

  const reportInputRef = useRef<HTMLInputElement>(null);
  const importInputRef = useRef<HTMLInputElement>(null);

  // Queries for symptoms & specialization catalog
  const { data: symptomsData, isLoading: isLoadingSymptoms } = useQuery({
    queryKey: ['symptoms-list'],
    queryFn: () => api.getSymptoms(),
    staleTime: 1000 * 60 * 60,
  });

  const { data: specCatalog } = useQuery({
    queryKey: ['doctor-specializations'],
    queryFn: () => api.getDoctorSpecializations(),
    staleTime: 1000 * 60 * 60,
  });

  const {
    data: reviewsData,
    isLoading: isLoadingReviews,
    refetch: refetchReviews,
  } = useQuery({
    queryKey: ['doctor-reviews', reviewsDoctor?.id],
    queryFn: () => api.getDoctorReviews(reviewsDoctor!.id, true),
    enabled: Boolean(reviewsDoctor),
  });

  // Analyze report mutation
  const analyzeReportMutation = useMutation({
    mutationFn: ({ file, text }: { file: File | null; text: string }) =>
      api.analyzeDoctorReport(file, text),
    onSuccess: (res) => {
      setReportPreview(res);
      if (res.observations?.detected_symptoms?.length) {
        setSymptoms((prev) => {
          const merged = [...prev];
          for (const s of res.observations.detected_symptoms) {
            if (!merged.includes(s)) merged.push(s);
          }
          return merged;
        });
      }
    },
  });

  // Main recommendation mutation
  const recommendMutation = useMutation({
    mutationFn: () => {
      const fd = new FormData();
      fd.append('symptoms', JSON.stringify(symptoms));
      if (symptomNotes.trim()) fd.append('symptom_notes', symptomNotes.trim());
      if (reportText.trim()) fd.append('report_text', reportText.trim());
      if (reportFile) fd.append('report_file', reportFile);
      if (preferredSpecialization) fd.append('preferred_specialization', preferredSpecialization);
      if (maxFee.trim()) fd.append('max_fee', maxFee.trim());
      if (location.trim()) fd.append('location', location.trim());
      if (coords) {
        fd.append('latitude', String(coords.lat));
        fd.append('longitude', String(coords.lon));
      }
      fd.append('preferred_distance_km', preferredDistanceKm || '25');
      if (minVerifiedRating) fd.append('min_verified_rating', minVerifiedRating);
      fd.append('auto_sync_registry', String(autoSyncRegistry));
      fd.append('top_k', '12');
      return api.recommendDoctors(fd);
    },
    onSuccess: (data: DoctorRecommendResponse) => {
      if (data.report_analysis) {
        setReportPreview(data.report_analysis);
      }
      // Expand first doctor's XAI breakdown automatically for immediate transparency
      if (data.recommendations.length > 0) {
        setExpandedXaiIds({ [data.recommendations[0].id]: true });
      }
      setCompareList([]);
    },
  });

  // Live Registry Sync mutation
  const syncRegistryMutation = useMutation({
    mutationFn: () =>
      api.syncDoctorRegistry({
        location: syncLocation.trim() || location.trim(),
        specialization: preferredSpecialization || '',
        latitude: coords?.lat ?? null,
        longitude: coords?.lon ?? null,
        radius_km: Number(preferredDistanceKm) || 20,
        source: syncSource,
        limit: 15,
      }),
    onSuccess: (res) => {
      setSyncStatus(res);
      if (recommendMutation.isSuccess) {
        recommendMutation.mutate();
      }
    },
  });

  // Dataset Import mutation
  const importMutation = useMutation({
    mutationFn: (file: File) => api.importDoctorsFile(file),
    onSuccess: (res) => {
      setImportStatus(
        `Imported ${res.imported_doctors} doctor profile(s) and ${res.imported_reviews} verified review(s).` +
          (res.errors.length ? ` Warnings: ${res.errors.join(' ')}` : '')
      );
      if (recommendMutation.isSuccess) {
        recommendMutation.mutate();
      }
    },
  });

  // Register Real Provider mutation
  const registerProviderMutation = useMutation({
    mutationFn: () =>
      api.createDoctorProfile({
        ...registerForm,
        consultation_fee: registerForm.consultation_fee ? Number(registerForm.consultation_fee) : null,
        external_source: 'clinic_registration',
      }),
    onSuccess: (doc) => {
      setRegisterMsg(`Registered ${doc.name} (${doc.specialization}).`);
      setRegisterForm({
        name: '',
        credential: '',
        specialization: 'General Medicine',
        clinic_name: '',
        city: '',
        state: '',
        country: '',
        consultation_fee: '',
        fee_currency: 'USD',
        phone: '',
        bio: '',
      });
      if (recommendMutation.isSuccess) {
        recommendMutation.mutate();
      }
    },
  });

  // Submit Verified Review mutation
  const submitReviewMutation = useMutation({
    mutationFn: () =>
      api.submitDoctorReview(reviewsDoctor!.id, {
        reviewer_name: reviewForm.reviewer_name,
        rating: Number(reviewForm.rating),
        review_text: reviewForm.review_text,
        verification_reference: reviewForm.verification_reference,
      }),
    onSuccess: (rev) => {
      setReviewSubmitMsg(
        rev.verification_status === 'verified'
          ? 'Verified review recorded and included in scoring.'
          : 'Review saved as pending verification (provide a clinic/visit reference ID to verify).'
      );
      setReviewForm({ reviewer_name: '', rating: '5', review_text: '', verification_reference: '' });
      refetchReviews();
      if (recommendMutation.isSuccess) {
        recommendMutation.mutate();
      }
    },
  });

  const handleUseCurrentLocation = () => {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = Number(pos.coords.latitude.toFixed(5));
        const lon = Number(pos.coords.longitude.toFixed(5));
        setCoords({ lat, lon });
        if (!location.trim()) {
          setLocation(`${lat}, ${lon}`);
        }
      },
      () => {
        // Ignore permission denial gracefully
      }
    );
  };

  const toggleCompare = (doc: RecommendedDoctor) => {
    setCompareList((prev) => {
      const exists = prev.some((d) => d.id === doc.id);
      if (exists) return prev.filter((d) => d.id !== doc.id);
      if (prev.length >= 3) return prev;
      return [...prev, doc];
    });
  };

  const recommendationData = recommendMutation.data;

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8 space-y-8 animate-fadeIn pb-24">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-2">
            <Badge variant="default" className="gap-1">
              <UserRoundCheck className="h-3.5 w-3.5" />
              Explainable AI · Semantic Recommender
            </Badge>
            <Badge variant="outline">Non-Diagnostic Clinical Navigation</Badge>
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-foreground">
            AI Doctor Recommendation System
          </h1>
          <p className="mt-1 text-sm sm:text-base text-muted-foreground max-w-2xl">
            Matches your symptoms, medical reports, budget, location, and verified patient reviews with transparent, explainable scoring.
          </p>
        </div>

        <Button
          type="button"
          variant="outline"
          onClick={() => setIsDataModalOpen(true)}
          className="gap-2 shrink-0"
        >
          <Database className="h-4 w-4 text-primary" />
          Provider Registry & Import
        </Button>
      </div>

      {/* Patient Intake & Preferences Form */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-primary" />
            Patient Symptoms, Medical Report & Preferences
          </CardTitle>
          <CardDescription>
            Provide any combination of symptoms, an optional medical report, and your budget or location preferences. Missing fields are handled gracefully.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          {/* 1. Symptoms */}
          <div className="space-y-3">
            <TagInput
              value={symptoms}
              onChange={setSymptoms}
              availableOptions={symptomsData?.results || []}
              placeholder={
                isLoadingSymptoms ? 'Loading clinical symptoms...' : 'Type symptoms (e.g., chest pain, back pain, skin rash)...'
              }
              label="1. Patient Symptoms"
              helperText="Select from standardized symptoms or type custom complaints and press Enter."
            />

            <div className="flex flex-wrap gap-1.5">
              {['chest pain', 'back pain', 'skin rash', 'headache', 'acidity', 'high fever', 'joint pain'].map(
                (suggest) => (
                  <button
                    key={suggest}
                    type="button"
                    onClick={() => {
                      if (!symptoms.includes(suggest)) setSymptoms([...symptoms, suggest]);
                    }}
                    className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium border border-border bg-muted/60 text-foreground hover:bg-primary/10 hover:border-primary/30 transition-colors"
                  >
                    + {suggest}
                  </button>
                )
              )}
            </div>

            <Textarea
              label="Additional Symptom Details (optional)"
              value={symptomNotes}
              onChange={(e) => setSymptomNotes(e.target.value)}
              placeholder="Describe duration, triggers, severity, or specific concerns (e.g., 'sharp lower back pain radiating to leg for 5 days')..."
              rows={2}
            />
          </div>

          {/* 2. Medical Report Upload & Extraction */}
          <div className="rounded-xl border border-border bg-muted/20 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
                  <FileUp className="h-4 w-4 text-primary" />
                  2. Medical Report (Optional)
                </h3>
                <p className="text-xs text-muted-foreground">
                  Upload PDF, TXT, CSV, JSON, or report images (PNG/JPG) for clinical term & biomarker extraction.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <input
                  ref={reportInputRef}
                  type="file"
                  accept=".pdf,.txt,.csv,.json,.png,.jpg,.jpeg,.webp"
                  className="hidden"
                  onChange={(e) => {
                    const file = e.target.files?.[0] || null;
                    setReportFile(file);
                    if (file) {
                      analyzeReportMutation.mutate({ file, text: reportText });
                    }
                  }}
                />
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => reportInputRef.current?.click()}
                  className="gap-1.5"
                >
                  <Upload className="h-3.5 w-3.5" />
                  {reportFile ? 'Change File' : 'Upload Report'}
                </Button>
                {(reportFile || reportText.trim()) && (
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={() => analyzeReportMutation.mutate({ file: reportFile, text: reportText })}
                    isLoading={analyzeReportMutation.isPending}
                  >
                    Extract Terms
                  </Button>
                )}
              </div>
            </div>

            {reportFile && (
              <div className="flex items-center justify-between rounded-lg border border-primary/30 bg-primary/5 px-3 py-2 text-xs">
                <span className="font-medium text-foreground truncate">{reportFile.name}</span>
                <button
                  type="button"
                  onClick={() => {
                    setReportFile(null);
                    setReportPreview(null);
                    if (reportInputRef.current) reportInputRef.current.value = '';
                  }}
                  className="text-muted-foreground hover:text-destructive ml-2"
                  aria-label="Remove uploaded report"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            )}

            <Textarea
              value={reportText}
              onChange={(e) => setReportText(e.target.value)}
              placeholder="Or paste lab values / report summary here (e.g., HbA1c: 7.8%, TSH: 6.4 mIU/L, ECG sinus tachycardia)..."
              rows={2}
            />

            {reportPreview && (
              <div className="rounded-lg border border-border bg-card p-3 space-y-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-foreground">
                    Extracted Report Observations ({reportPreview.extraction_method})
                  </span>
                  <Badge variant="outline">Non-Diagnostic Extraction</Badge>
                </div>
                {reportPreview.warnings?.length > 0 && (
                  <p className="text-warning">{reportPreview.warnings.join(' ')}</p>
                )}
                {reportPreview.observations.observed_panels.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 items-center">
                    <span className="text-muted-foreground font-medium">Panels:</span>
                    {reportPreview.observations.observed_panels.map((p, i) => (
                      <Badge key={i} variant="secondary" className="text-[11px]">
                        {p}
                      </Badge>
                    ))}
                  </div>
                )}
                {reportPreview.observations.extracted_measurements.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 items-center">
                    <span className="text-muted-foreground font-medium">Values:</span>
                    {reportPreview.observations.extracted_measurements.slice(0, 6).map((m, i) => (
                      <span key={i} className="rounded bg-muted px-2 py-0.5 text-[11px]">
                        {m}
                      </span>
                    ))}
                  </div>
                )}
                {reportPreview.observations.detected_symptoms.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 items-center">
                    <span className="text-muted-foreground font-medium">Detected Symptoms:</span>
                    {reportPreview.observations.detected_symptoms.map((s, i) => (
                      <Badge key={i} variant="default" className="text-[11px]">
                        {s}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* 3. Preferences: Specialization, Fee, Location, Distance, Rating */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="space-y-1.5">
              <label className="block text-sm font-medium text-foreground">
                3. Preferred Specialization
              </label>
              <select
                value={preferredSpecialization}
                onChange={(e) => setPreferredSpecialization(e.target.value)}
                className="flex h-11 w-full rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
              >
                <option value="">Auto-match from symptoms</option>
                {specCatalog?.results.map((s) => (
                  <option key={s.name} value={s.name}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>

            <Input
              label="4. Max Consultation Fee"
              type="number"
              min="0"
              step="1"
              value={maxFee}
              onChange={(e) => setMaxFee(e.target.value)}
              placeholder="e.g., 100 (optional)"
            />

            <div className="space-y-1.5">
              <label className="block text-sm font-medium text-foreground">
                5. Patient Location
              </label>
              <div className="flex gap-1.5">
                <Input
                  value={location}
                  onChange={(e) => {
                    setLocation(e.target.value);
                    setCoords(null);
                  }}
                  placeholder="City / State (e.g., Boston)"
                />
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  onClick={handleUseCurrentLocation}
                  title="Use my current GPS coordinates"
                  aria-label="Use my current GPS coordinates"
                  className="shrink-0 h-12 w-12"
                >
                  <Navigation className={cn('h-4 w-4', coords ? 'text-primary' : 'text-muted-foreground')} />
                </Button>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div className="space-y-1.5">
                <label className="block text-sm font-medium text-foreground">Max Distance</label>
                <select
                  value={preferredDistanceKm}
                  onChange={(e) => setPreferredDistanceKm(e.target.value)}
                  className="flex h-12 w-full rounded-lg border border-input bg-background px-2.5 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="10">10 km</option>
                  <option value="25">25 km</option>
                  <option value="50">50 km</option>
                  <option value="100">100 km</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <label className="block text-sm font-medium text-foreground">Min Rating</label>
                <select
                  value={minVerifiedRating}
                  onChange={(e) => setMinVerifiedRating(e.target.value)}
                  className="flex h-12 w-full rounded-lg border border-input bg-background px-2.5 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="">Any</option>
                  <option value="3.5">3.5+ ★</option>
                  <option value="4.0">4.0+ ★</option>
                  <option value="4.5">4.5+ ★</option>
                </select>
              </div>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-2 border-t border-border">
            <label className="inline-flex items-center gap-2 text-xs sm:text-sm text-muted-foreground cursor-pointer select-none">
              <input
                type="checkbox"
                checked={autoSyncRegistry}
                onChange={(e) => setAutoSyncRegistry(e.target.checked)}
                className="h-4 w-4 rounded border-input text-primary focus:ring-ring"
              />
              <span>
                Fetch live local doctors &amp; ratings (Google Places primary, OpenStreetMap / NPI fallback)
              </span>
            </label>

            <Button
              type="button"
              size="lg"
              onClick={() => recommendMutation.mutate()}
              isLoading={recommendMutation.isPending}
              className="gap-2 w-full sm:w-auto"
            >
              <Stethoscope className="h-5 w-5" />
              Find Recommended Doctors
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Loading Skeleton */}
      {recommendMutation.isPending && (
        <div className="space-y-4">
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-44 w-full" />
          <Skeleton className="h-44 w-full" />
        </div>
      )}

      {/* Error State */}
      {recommendMutation.isError && (
        <ErrorState
          title="Recommendation Error"
          message={(recommendMutation.error as any)?.message || 'Unable to generate doctor recommendations.'}
          onRetry={() => recommendMutation.mutate()}
        />
      )}

      {/* Results Section */}
      {recommendMutation.isSuccess && recommendationData && (
        <div className="space-y-6 animate-fadeIn">
          {/* Clinical Decision-Support Disclaimer */}
          <Alert variant="info" title="Clinical Decision-Support Notice">
            {recommendationData.clinical_disclaimer}
          </Alert>

          {/* AI Specialization Identification */}
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base sm:text-lg flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-primary" />
                AI-Identified Relevant Specializations
              </CardTitle>
              <CardDescription>
                Derived using semantic clinical embeddings, TF-IDF similarity, and symptom/report alignment (without diagnosing any condition).
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {recommendationData.specialization_insights.map((spec, idx) => (
                  <div
                    key={spec.specialization}
                    className={cn(
                      'rounded-xl border p-3.5 space-y-1.5',
                      idx === 0 ? 'border-primary/40 bg-primary/5' : 'border-border bg-card'
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-sm text-foreground">{spec.specialization}</span>
                      <Badge variant={idx === 0 ? 'default' : 'secondary'}>
                        {spec.confidence.toFixed(0)}% Match
                      </Badge>
                    </div>
                    <p className="text-xs text-muted-foreground leading-relaxed">{spec.reason}</p>
                  </div>
                ))}
              </div>

              {recommendationData.patient_context.missing_inputs.length > 0 && (
                <p className="text-xs text-muted-foreground pt-1">
                  <strong>Handled missing inputs:</strong>{' '}
                  {recommendationData.patient_context.missing_inputs.join(' ')}
                </p>
              )}

              {recommendationData.registry_sync && (
                <div className="rounded-lg border border-border bg-muted/40 p-3 text-xs space-y-1">
                  <div className="font-semibold text-foreground">
                    Live Registry Sync: {recommendationData.registry_sync.total_upserted} provider(s) synced
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {recommendationData.registry_sync.sources.map((src) => (
                      <Badge
                        key={src.source}
                        variant={src.reachable ? 'success' : 'warning'}
                        className="text-[11px]"
                      >
                        {SOURCE_LABELS[src.source] || src.source}:{' '}
                        {src.reachable ? `${src.fetched} fetched` : `Unreachable (${src.error?.slice(0, 50)})`}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Ranked Doctor Recommendations */}
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg sm:text-xl font-bold text-foreground">
                Ranked Doctor Recommendations ({recommendationData.returned_count})
              </h2>
              <span className="text-xs text-muted-foreground">
                Evaluated {recommendationData.total_profiles_evaluated} verified/cached provider profile(s)
              </span>
            </div>

            {recommendationData.recommendations.length === 0 ? (
              <EmptyState
                icon={<Database className="h-7 w-7" />}
                title="No Real Doctor Profiles Cached Yet"
                description="To ensure authenticity, this platform never generates fake doctors, ratings, or reviews. Sync real providers from a public registry or import your verified clinic CSV/JSON dataset."
                action={
                  <div className="flex flex-wrap justify-center gap-2">
                    <Button onClick={() => setIsDataModalOpen(true)} className="gap-2">
                      <RefreshCw className="h-4 w-4" />
                      Sync Registry / Import Dataset
                    </Button>
                  </div>
                }
              />
            ) : (
              <div className="space-y-4">
                {recommendationData.recommendations.map((doc, idx) => {
                  const isExpanded = Boolean(expandedXaiIds[doc.id]);
                  const isCompared = compareList.some((d) => d.id === doc.id);

                  return (
                    <Card
                      key={doc.id}
                      className={cn(
                        'transition-all',
                        idx === 0 && 'border-primary/40 shadow-md',
                        isCompared && 'ring-2 ring-primary'
                      )}
                    >
                      <CardContent className="p-5 space-y-4">
                        {/* Top Header Row */}
                        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="inline-flex h-6 px-2 items-center justify-center rounded-md bg-primary/15 text-primary text-xs font-bold">
                                #{idx + 1}
                              </span>
                              <h3 className="text-lg font-bold text-foreground">
                                {doc.name}
                                {doc.credential ? `, ${doc.credential}` : ''}
                              </h3>
                              <Badge variant="default">{doc.specialization}</Badge>
                              <Badge variant="outline" className="text-[11px]">
                                {SOURCE_LABELS[doc.external_source] || doc.external_source}
                              </Badge>
                            </div>
                            {(doc.clinic_name || doc.city || doc.address) && (
                              <p className="text-xs sm:text-sm text-muted-foreground">
                                {[doc.clinic_name, doc.address, doc.city, doc.state, doc.country]
                                  .filter(Boolean)
                                  .join(' · ')}
                              </p>
                            )}
                          </div>

                          {/* Recommendation Score Pill */}
                          <div className="flex sm:flex-col items-center sm:items-end justify-between gap-1 shrink-0">
                            <div className="inline-flex items-center gap-1.5 rounded-xl bg-primary/10 border border-primary/25 px-3 py-1.5">
                              <span className="text-lg font-extrabold text-primary">
                                {doc.recommendation_score.toFixed(1)}
                              </span>
                              <span className="text-[11px] font-medium text-muted-foreground">/ 100</span>
                            </div>
                            <span className="text-[11px] text-muted-foreground">Match Score</span>
                          </div>
                        </div>

                        {/* Key Metrics Strip */}
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs">
                          <div className="flex items-center gap-2 rounded-lg bg-muted/50 px-3 py-2">
                            <DollarSign className="h-4 w-4 text-primary shrink-0" />
                            <div>
                              <span className="text-muted-foreground block text-[11px]">Consultation Fee</span>
                              <span className="font-semibold text-foreground">
                                {doc.consultation_fee !== null
                                  ? `${doc.fee_currency} ${doc.consultation_fee.toFixed(0)}`
                                  : 'Not listed by registry'}
                              </span>
                            </div>
                          </div>

                          <div className="flex items-center gap-2 rounded-lg bg-muted/50 px-3 py-2">
                            <MapPin className="h-4 w-4 text-primary shrink-0" />
                            <div>
                              <span className="text-muted-foreground block text-[11px]">Location / Distance</span>
                              <span className="font-semibold text-foreground">
                                {doc.distance_km !== null
                                  ? `${doc.distance_km.toFixed(1)} km away`
                                  : doc.city || 'Location unavailable'}
                              </span>
                            </div>
                          </div>

                          <div className="flex items-center gap-2 rounded-lg bg-muted/50 px-3 py-2">
                            <Star className="h-4 w-4 text-amber-500 shrink-0" />
                            <div>
                              <span className="text-muted-foreground block text-[11px]">Verified Reviews</span>
                              <span className="font-semibold text-foreground">
                                {doc.verified_rating !== null
                                  ? `${doc.verified_rating.toFixed(1)} ★ (${doc.verified_review_count} verified)`
                                  : 'No verified reviews yet'}
                              </span>
                            </div>
                          </div>
                        </div>

                        {/* Primary XAI Summary */}
                        <div className="rounded-xl border border-primary/20 bg-primary/5 p-3.5 text-xs sm:text-sm text-foreground leading-relaxed">
                          <span className="font-semibold text-primary">Why Recommended: </span>
                          {doc.xai_explanation.summary}
                        </div>

                        {/* Expandable Full XAI Breakdown */}
                        {isExpanded && (
                          <div className="rounded-xl border border-border bg-muted/20 p-4 space-y-3 text-xs animate-fadeIn">
                            <h4 className="font-semibold text-foreground uppercase tracking-wider text-[11px]">
                              Explainable AI (XAI) Factor Breakdown
                            </h4>

                            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                              <div className="space-y-1">
                                <div className="flex justify-between font-medium">
                                  <span>Specialization Match</span>
                                  <span className="text-primary">
                                    {doc.score_breakdown.specialization_score.toFixed(0)}% (weight{' '}
                                    {((doc.score_breakdown.active_weights.specialization || 0) * 100).toFixed(0)}%)
                                  </span>
                                </div>
                                <p className="text-muted-foreground">{doc.xai_explanation.specialization_match}</p>
                              </div>

                              <div className="space-y-1">
                                <div className="flex justify-between font-medium">
                                  <span>Consultation Budget Fit</span>
                                  <span className="text-primary">
                                    {doc.score_breakdown.fee_score !== null
                                      ? `${doc.score_breakdown.fee_score.toFixed(0)}% (weight ${(
                                          (doc.score_breakdown.active_weights.fee || 0) * 100
                                        ).toFixed(0)}%)`
                                      : 'N/A (Re-weighted)'}
                                  </span>
                                </div>
                                <p className="text-muted-foreground">{doc.xai_explanation.fee_match}</p>
                              </div>

                              <div className="space-y-1">
                                <div className="flex justify-between font-medium">
                                  <span>Geographical Proximity</span>
                                  <span className="text-primary">
                                    {doc.score_breakdown.location_score !== null
                                      ? `${doc.score_breakdown.location_score.toFixed(0)}% (weight ${(
                                          (doc.score_breakdown.active_weights.location || 0) * 100
                                        ).toFixed(0)}%)`
                                      : 'N/A (Re-weighted)'}
                                  </span>
                                </div>
                                <p className="text-muted-foreground">{doc.xai_explanation.location_match}</p>
                              </div>

                              <div className="space-y-1">
                                <div className="flex justify-between font-medium">
                                  <span>Verified Patient Reviews</span>
                                  <span className="text-primary">
                                    {doc.score_breakdown.review_score !== null
                                      ? `${doc.score_breakdown.review_score.toFixed(0)}% (weight ${(
                                          (doc.score_breakdown.active_weights.reviews || 0) * 100
                                        ).toFixed(0)}%)`
                                      : 'N/A (Re-weighted)'}
                                  </span>
                                </div>
                                <p className="text-muted-foreground">{doc.xai_explanation.review_evaluation}</p>
                              </div>
                            </div>

                            {doc.verified_reviews_preview.length > 0 && (
                              <div className="pt-2 border-t border-border/60 space-y-1.5">
                                <span className="font-semibold text-foreground block">
                                  Verified Review Highlights:
                                </span>
                                {doc.verified_reviews_preview.map((rev, rIdx) => (
                                  <div key={rIdx} className="rounded-lg bg-card border border-border/60 p-2.5">
                                    <div className="flex items-center justify-between">
                                      <span className="font-medium text-foreground">{rev.reviewer_name}</span>
                                      <span className="text-amber-500 font-semibold">{rev.rating} ★</span>
                                    </div>
                                    <p className="text-muted-foreground mt-0.5">{rev.review_text}</p>
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        )}

                        {/* Card Footer Actions */}
                        <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border/60">
                          <div className="flex items-center gap-2">
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              onClick={() =>
                                setExpandedXaiIds((prev) => ({ ...prev, [doc.id]: !prev[doc.id] }))
                              }
                              className="gap-1 text-xs"
                            >
                              {isExpanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                              {isExpanded ? 'Hide XAI Breakdown' : 'View XAI Breakdown'}
                            </Button>

                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                setReviewsDoctor(doc);
                                setReviewSubmitMsg(null);
                              }}
                              className="gap-1 text-xs"
                            >
                              <MessageSquareText className="h-3.5 w-3.5" />
                              Reviews ({doc.verified_review_count})
                            </Button>

                            {doc.place_url && (
                              <a
                                href={doc.place_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 text-xs text-primary hover:underline px-2 py-1"
                              >
                                <ExternalLink className="h-3 w-3" />
                                Maps
                              </a>
                            )}
                          </div>

                          <label className="inline-flex items-center gap-2 text-xs font-medium cursor-pointer select-none px-2.5 py-1.5 rounded-lg border border-border hover:bg-muted/60">
                            <input
                              type="checkbox"
                              checked={isCompared}
                              onChange={() => toggleCompare(doc)}
                              disabled={!isCompared && compareList.length >= 3}
                              className="h-4 w-4 rounded border-input text-primary"
                            />
                            <Scale className="h-3.5 w-3.5 text-primary" />
                            <span>Compare</span>
                          </label>
                        </div>
                      </CardContent>
                    </Card>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Sticky Compare Bar */}
      {compareList.length > 0 && (
        <div className="fixed bottom-20 md:bottom-4 left-1/2 -translate-x-1/2 z-40 w-[92%] max-w-2xl rounded-2xl border border-primary/40 bg-card/95 backdrop-blur-md shadow-xl p-3 flex items-center justify-between gap-3">
          <div className="text-xs sm:text-sm">
            <span className="font-semibold text-foreground">{compareList.length} selected</span>
            <span className="text-muted-foreground hidden sm:inline">
              {' '}
              ({compareList.map((d) => d.name).join(', ')})
            </span>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <Button type="button" variant="ghost" size="sm" onClick={() => setCompareList([])}>
              Clear
            </Button>
            <Button
              type="button"
              size="sm"
              disabled={compareList.length < 2}
              onClick={() => setIsCompareOpen(true)}
              className="gap-1.5"
            >
              <Scale className="h-4 w-4" />
              Compare ({compareList.length})
            </Button>
          </div>
        </div>
      )}

      {/* Side-by-Side Doctor Comparison Modal */}
      <Modal
        isOpen={isCompareOpen}
        onClose={() => setIsCompareOpen(false)}
        title="Compare Recommended Doctors"
        description="Side-by-side comparison of clinical fit, fee, distance, verified reviews, and XAI reasoning."
        className="sm:max-w-4xl"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-xs sm:text-sm border-collapse text-left">
            <thead>
              <tr className="border-b border-border bg-muted/50">
                <th className="p-3 font-semibold text-muted-foreground">Criterion</th>
                {compareList.map((d) => (
                  <th key={d.id} className="p-3 font-bold text-foreground min-w-[180px]">
                    {d.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              <tr>
                <td className="p-3 font-medium text-muted-foreground">Match Score</td>
                {compareList.map((d) => (
                  <td key={d.id} className="p-3 font-bold text-primary">
                    {d.recommendation_score.toFixed(1)} / 100
                  </td>
                ))}
              </tr>
              <tr>
                <td className="p-3 font-medium text-muted-foreground">Specialization</td>
                {compareList.map((d) => (
                  <td key={d.id} className="p-3">
                    <Badge variant="default">{d.specialization}</Badge>
                  </td>
                ))}
              </tr>
              <tr>
                <td className="p-3 font-medium text-muted-foreground">Consultation Fee</td>
                {compareList.map((d) => (
                  <td key={d.id} className="p-3">
                    {d.consultation_fee !== null
                      ? `${d.fee_currency} ${d.consultation_fee.toFixed(0)}`
                      : 'Not listed'}
                  </td>
                ))}
              </tr>
              <tr>
                <td className="p-3 font-medium text-muted-foreground">Location & Distance</td>
                {compareList.map((d) => (
                  <td key={d.id} className="p-3">
                    {[d.city, d.state].filter(Boolean).join(', ') || 'N/A'}
                    {d.distance_km !== null ? ` (${d.distance_km.toFixed(1)} km)` : ''}
                  </td>
                ))}
              </tr>
              <tr>
                <td className="p-3 font-medium text-muted-foreground">Verified Reviews</td>
                {compareList.map((d) => (
                  <td key={d.id} className="p-3">
                    {d.verified_rating !== null
                      ? `${d.verified_rating.toFixed(1)} ★ (${d.verified_review_count})`
                      : 'None yet'}
                  </td>
                ))}
              </tr>
              <tr>
                <td className="p-3 font-medium text-muted-foreground">XAI Reason</td>
                {compareList.map((d) => (
                  <td key={d.id} className="p-3 text-xs text-muted-foreground leading-relaxed">
                    {d.xai_explanation.summary}
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      </Modal>

      {/* Verified Reviews Modal */}
      <Modal
        isOpen={Boolean(reviewsDoctor)}
        onClose={() => setReviewsDoctor(null)}
        title={reviewsDoctor ? `Reviews for ${reviewsDoctor.name}` : 'Doctor Reviews'}
        description="Only visit-verified reviews contribute to recommendation scoring."
        className="sm:max-w-xl"
      >
        <div className="space-y-5">
          {isLoadingReviews ? (
            <Skeleton className="h-24 w-full" />
          ) : reviewsData?.results.length ? (
            <div className="space-y-2.5 max-h-60 overflow-y-auto pr-1">
              {reviewsData.results.map((rev) => (
                <div key={rev.id} className="rounded-xl border border-border p-3 text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-foreground">{rev.reviewer_name}</span>
                    <div className="flex items-center gap-2">
                      <Badge variant={rev.verification_status === 'verified' ? 'success' : 'warning'}>
                        {rev.verification_status === 'verified' ? 'Verified Visit' : 'Pending Verification'}
                      </Badge>
                      <span className="font-bold text-amber-500">{rev.rating} ★</span>
                    </div>
                  </div>
                  <p className="text-muted-foreground leading-relaxed">{rev.review_text}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">No patient reviews recorded yet for this provider.</p>
          )}

          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitReviewMutation.mutate();
            }}
            className="space-y-3 pt-3 border-t border-border"
          >
            <h4 className="text-sm font-semibold text-foreground">Submit a Patient Review</h4>
            {reviewSubmitMsg && (
              <Alert variant="success">{reviewSubmitMsg}</Alert>
            )}
            <div className="grid grid-cols-2 gap-2">
              <Input
                label="Your Name"
                required
                value={reviewForm.reviewer_name}
                onChange={(e) => setReviewForm({ ...reviewForm, reviewer_name: e.target.value })}
                placeholder="e.g., A. Sharma"
              />
              <div className="space-y-1.5">
                <label className="block text-sm font-medium text-foreground">Rating</label>
                <select
                  value={reviewForm.rating}
                  onChange={(e) => setReviewForm({ ...reviewForm, rating: e.target.value })}
                  className="flex h-12 w-full rounded-lg border border-input bg-background px-3 text-sm"
                >
                  <option value="5">5 ★ — Excellent</option>
                  <option value="4">4 ★ — Good</option>
                  <option value="3">3 ★ — Average</option>
                  <option value="2">2 ★ — Fair</option>
                  <option value="1">1 ★ — Poor</option>
                </select>
              </div>
            </div>
            <Input
              label="Visit Verification Reference (optional)"
              value={reviewForm.verification_reference}
              onChange={(e) => setReviewForm({ ...reviewForm, verification_reference: e.target.value })}
              placeholder="Appointment / Receipt ID (required for Verified badge)"
            />
            <Textarea
              label="Review Comment"
              required
              rows={2}
              value={reviewForm.review_text}
              onChange={(e) => setReviewForm({ ...reviewForm, review_text: e.target.value })}
              placeholder="Share your genuine consultation experience..."
            />
            <Button type="submit" isLoading={submitReviewMutation.isPending} className="w-full">
              Submit Review
            </Button>
          </form>
        </div>
      </Modal>

      {/* Provider Registry Sync & Dataset Import Modal */}
      <Modal
        isOpen={isDataModalOpen}
        onClose={() => setIsDataModalOpen(false)}
        title="Provider Registry & Verified Dataset Manager"
        description="Sync real providers from public registries or import verified clinic CSV/JSON records. Zero synthetic/fake profiles."
        className="sm:max-w-2xl"
      >
        <div className="space-y-6">
          {/* 1. Live Public Registry Sync */}
          <div className="rounded-xl border border-border p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-sm font-semibold text-foreground flex items-center gap-2">
                <RefreshCw className="h-4 w-4 text-primary" />
                1. Sync Live Doctors (Google Places Primary / OSM &amp; NPI Fallback)
              </h4>
              <Badge variant={specCatalog?.google_places_configured ? 'success' : 'warning'}>
                {specCatalog?.google_places_configured ? 'Google Places Key Active' : 'Google Key Not Set in .env'}
              </Badge>
            </div>
            {!specCatalog?.google_places_configured && (
              <p className="text-xs text-muted-foreground">
                Add <code className="rounded bg-muted px-1 py-0.5">GOOGLE_PLACES_API_KEY</code> to your root{' '}
                <code className="rounded bg-muted px-1 py-0.5">.env</code> to enable Google Places ratings &amp; local clinic search. OpenStreetMap / NPI fallback remains available.
              </p>
            )}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              <Input
                value={syncLocation}
                onChange={(e) => setSyncLocation(e.target.value)}
                placeholder={location || 'City / Region (e.g., Pune, Maharashtra or Boston, MA)'}
              />
              <select
                value={syncSource}
                onChange={(e) => setSyncSource(e.target.value as any)}
                className="flex h-12 w-full rounded-lg border border-input bg-background px-3 text-sm"
              >
                <option value="auto">Auto (Google Places + OSM/NPI fallback)</option>
                <option value="google_places">Google Places API (New) Only</option>
                <option value="osm">OpenStreetMap Overpass Only (Free)</option>
                <option value="npi">US NPI Registry Only (US)</option>
                <option value="all">All Sources</option>
              </select>
            </div>
            <Button
              type="button"
              onClick={() => syncRegistryMutation.mutate()}
              isLoading={syncRegistryMutation.isPending}
              disabled={!syncLocation.trim() && !location.trim() && !coords}
              className="gap-2"
            >
              <RefreshCw className="h-4 w-4" />
              Fetch & Cache Real Providers
            </Button>

            {syncStatus && (
              <div className="rounded-lg bg-muted/50 p-3 text-xs space-y-1.5">
                <p className="font-semibold">
                  Synced {syncStatus.total_upserted} provider(s) ({syncStatus.total_fetched} fetched).
                </p>
                {syncStatus.sources.map((s) => (
                  <div key={s.source} className="flex items-center justify-between gap-2">
                    <span>{SOURCE_LABELS[s.source] || s.source}</span>
                    {s.reachable ? (
                      <Badge variant="success">{s.fetched} retrieved</Badge>
                    ) : (
                      <span className="text-warning truncate max-w-[260px]" title={s.error || ''}>
                        Unreachable: {s.error}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* 2. Import CSV/JSON Dataset */}
          <div className="rounded-xl border border-border p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-sm font-semibold text-foreground flex items-center gap-2">
                <Upload className="h-4 w-4 text-primary" />
                2. Import Verified Clinic CSV / JSON Dataset
              </h4>
              <a
                href={`${API_BASE_URL}/doctors/import-template/`}
                download="doctor_import_schema_template.csv"
                className="inline-flex items-center gap-1 text-xs text-primary hover:underline"
              >
                <Download className="h-3.5 w-3.5" />
                Download CSV Schema Template
              </a>
            </div>
            <input
              ref={importInputRef}
              type="file"
              accept=".csv,.json"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) importMutation.mutate(file);
              }}
            />
            <Button
              type="button"
              variant="outline"
              onClick={() => importInputRef.current?.click()}
              isLoading={importMutation.isPending}
              className="gap-2"
            >
              <Upload className="h-4 w-4" />
              Select CSV or JSON File
            </Button>
            {importStatus && <Alert variant="success">{importStatus}</Alert>}
            {importMutation.isError && (
              <Alert variant="danger">{(importMutation.error as any)?.message}</Alert>
            )}
          </div>

          {/* 3. Register Single Verified Provider */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              registerProviderMutation.mutate();
            }}
            className="rounded-xl border border-border p-4 space-y-3"
          >
            <h4 className="text-sm font-semibold text-foreground flex items-center gap-2">
              <Plus className="h-4 w-4 text-primary" />
              3. Register Verified Clinic / Doctor Profile
            </h4>
            {registerMsg && <Alert variant="success">{registerMsg}</Alert>}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <Input
                required
                placeholder="Doctor Name (e.g., Dr. Priya Nair)"
                value={registerForm.name}
                onChange={(e) => setRegisterForm({ ...registerForm, name: e.target.value })}
              />
              <select
                value={registerForm.specialization}
                onChange={(e) => setRegisterForm({ ...registerForm, specialization: e.target.value })}
                className="flex h-12 w-full rounded-lg border border-input bg-background px-3 text-sm"
              >
                {specCatalog?.results.map((s) => (
                  <option key={s.name} value={s.name}>
                    {s.name}
                  </option>
                ))}
              </select>
              <Input
                placeholder="Clinic / Hospital Name"
                value={registerForm.clinic_name}
                onChange={(e) => setRegisterForm({ ...registerForm, clinic_name: e.target.value })}
              />
              <Input
                placeholder="City"
                value={registerForm.city}
                onChange={(e) => setRegisterForm({ ...registerForm, city: e.target.value })}
              />
              <Input
                type="number"
                min="0"
                placeholder="Consultation Fee"
                value={registerForm.consultation_fee}
                onChange={(e) => setRegisterForm({ ...registerForm, consultation_fee: e.target.value })}
              />
              <Input
                placeholder="Currency (USD, INR, EUR)"
                value={registerForm.fee_currency}
                onChange={(e) => setRegisterForm({ ...registerForm, fee_currency: e.target.value })}
              />
            </div>
            <Button type="submit" variant="secondary" isLoading={registerProviderMutation.isPending}>
              Save Provider Profile
            </Button>
          </form>
        </div>
      </Modal>
    </div>
  );
};
