/**
 * Centralized API client with timeouts, typed responses, and friendly error handling.
 */

const getApiBaseUrl = (): string => {
  const envUrl = import.meta.env.VITE_API_URL;
  if (
    typeof window !== 'undefined' &&
    window.location.hostname &&
    window.location.hostname !== 'localhost' &&
    window.location.hostname !== '127.0.0.1'
  ) {
    if (!envUrl || envUrl.includes('localhost') || envUrl.includes('127.0.0.1')) {
      return `http://${window.location.hostname}:8000/api/v1`;
    }
  }
  return envUrl || 'http://localhost:8000/api/v1';
};

export const API_BASE_URL = getApiBaseUrl();

export const getActiveLanguage = (): 'en' | 'hi' | 'mr' => {
  if (typeof window === 'undefined') return 'en';
  const lang = window.localStorage.getItem('healthai_lang');
  return lang === 'hi' || lang === 'mr' ? lang : 'en';
};

export interface ApiError {
  code: string;
  message: string;
  fields?: Record<string, string[]>;
  status?: number;
}

export class ApiException extends Error {
  code: string;
  fields?: Record<string, string[]>;
  status?: number;

  constructor(error: ApiError) {
    super(error.message);
    this.name = 'ApiException';
    this.code = error.code;
    this.fields = error.fields;
    this.status = error.status;
  }
}

async function request<T>(
  endpoint: string,
  options: RequestInit = {},
  timeoutMs: number = 25000
): Promise<T> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  const signal = options.signal
    ? (options.signal as any)
    : controller.signal;

  try {
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...options,
      signal,
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        ...(options.headers || {}),
      },
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      let errData: any;
      try {
        errData = await response.json();
      } catch {
        errData = {
          code: 'server_error',
          message: `Server returned HTTP ${response.status}`,
        };
      }
      throw new ApiException({
        code: errData.code || 'request_failed',
        message: errData.message || 'Request failed. Please try again.',
        fields: errData.fields || {},
        status: response.status,
      });
    }

    return (await response.json()) as T;
  } catch (error: any) {
    clearTimeout(timeoutId);
    if (error instanceof ApiException) {
      throw error;
    }
    if (error.name === 'AbortError') {
      throw new ApiException({
        code: 'timeout',
        message: 'The request timed out. Please check your connection and try again.',
      });
    }
    throw new ApiException({
      code: 'network_error',
      message: error.message || 'Network error. Please verify the backend server is running.',
    });
  }
}

// ----------------- Type Definitions -----------------

export interface SymptomItem {
  id: string;
  label: string;
  query_name: string;
}

export interface DiseaseConfidence {
  disease: string;
  confidence: number;
  reasoning?: string;
}

export interface DiseaseFollowUpQuestion {
  id: string;
  question: string;
  options: string[];
}

export interface DiseaseTriagePayload {
  symptoms: string[];
  age?: number | null;
  sex?: string;
  duration_days?: number | null;
  severity?: 'mild' | 'moderate' | 'severe';
  follow_up_answers?: Record<string, string>;
  notes?: string;
}

export interface DiseaseTriageResult extends DiseasePredictionResult {
  mode: string;
  recommended_drugs?: ConditionDrugItem[];
  triage: {
    level: 'low' | 'moderate' | 'high';
    label: string;
    reasoning: string;
    red_flags: string[];
  };
  recommended_specialist: string;
  specialist_reason: string;
  follow_up_recommended: boolean;
  pipeline_sources: {
    groq_llm: boolean;
    random_forest_baseline: boolean;
  };
  clinical_disclaimer: string;
}

export interface DiseasePredictionResult {
  success: boolean;
  disease: string;
  predicted_disease: string;
  matched_symptoms: string[];
  confidence_scores: DiseaseConfidence[];
  description: string;
  precautions: string[];
  medications: string[];
  diet: string[];
  workout: string[];
}

export interface ConditionDrugItem {
  name: string;
  reason_category: string;
  description: string;
  buy_link: string;
}

export interface DiseaseSearchItem {
  disease: string;
  source?: 'verified_dataset' | 'clinical_ai_reference';
  description: string;
  common_symptoms?: string[];
  precautions: string[];
  medications: string[];
  recommended_drugs?: ConditionDrugItem[];
  diet: string[];
  workout: string[];
  red_flags?: string[];
  recommended_specialist?: string;
}

export interface DrugRecommendationItem {
  name: string;
  similarity_percent: number;
  description: string;
  buy_link: string;
}

export interface DrugRecommendationResult {
  success: boolean;
  medicine: string;
  description: string;
  recommendations: DrugRecommendationItem[];
}

export interface DrugPaginatedResult {
  count: number;
  page: number;
  page_size: number;
  total_pages: number;
  results: string[];
}

export interface HeartFieldOption {
  value: string;
  label: string;
}

export interface HeartFieldSchema {
  name: string;
  label: string;
  help: string;
  default: string;
  options: HeartFieldOption[];
}

export interface HeartOptionsSchema {
  demographics: HeartFieldSchema[];
  medical_history: HeartFieldSchema[];
  lifestyle: HeartFieldSchema[];
}

export interface HeartPieChartItem {
  feature: string;
  raw_feature?: string;
  importance: number;
}

export interface HeartFactorImportance {
  feature: string;
  label: string;
  importance: number;
}

export interface HeartAssessmentResult {
  success: boolean;
  risk_score: number;
  risk_level: 'Low' | 'Moderate' | 'High' | 'Very High';
  risk_summary: string;
  recommendations: string[];
  pie_chart_data: HeartPieChartItem[];
  factor_importances: HeartFactorImportance[];
  disclaimer: string;
}

export interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
}

export interface ChatResponse {
  role: 'assistant';
  content: string;
  sources: string[];
}

export interface SpecializationCatalogItem {
  name: string;
  description: string;
  common_symptoms: string[];
  common_report_markers: string[];
}

export interface SpecializationInsight {
  specialization: string;
  confidence: number;
  matched_symptoms: string[];
  matched_report_terms: string[];
  semantic_similarity: number;
  reason: string;
}

export interface ReportObservations {
  has_text: boolean;
  char_count: number;
  text_preview: string;
  detected_symptoms: string[];
  observed_panels: string[];
  extracted_measurements: string[];
}

export interface ReportAnalysisResult {
  filename: string;
  file_type: string;
  extraction_method: string;
  warnings: string[];
  observations: ReportObservations;
  suggested_specializations: SpecializationInsight[];
  clinical_disclaimer: string;
}

export interface DoctorReviewPreview {
  reviewer_name: string;
  rating: number;
  review_text: string;
  verification_reference: string;
  created_at: string;
}

export interface DoctorVerifiedReview {
  id: number;
  doctor: number;
  reviewer_name: string;
  rating: number;
  review_text: string;
  visit_verified: boolean;
  verification_reference: string;
  verification_status: 'verified' | 'pending';
  created_at: string;
}

export interface DoctorScoreBreakdown {
  specialization_score: number;
  fee_score: number | null;
  location_score: number | null;
  review_score: number | null;
  active_weights: Record<string, number>;
}

export interface DoctorXAIExplanation {
  summary: string;
  specialization_match: string;
  fee_match: string;
  fee_status: string;
  location_match: string;
  location_status: string;
  review_evaluation: string;
  missing_data_notes: string[];
}

export interface RecommendedDoctor {
  id: number;
  name: string;
  credential: string;
  specialization: string;
  sub_specialties: string[];
  clinic_name: string;
  address: string;
  city: string;
  state: string;
  country: string;
  postal_code: string;
  phone: string;
  latitude: number | null;
  longitude: number | null;
  distance_km: number | null;
  consultation_fee: number | null;
  fee_currency: string;
  years_experience: number | null;
  languages: string[];
  bio: string;
  external_source: string;
  npi_number: string;
  place_url?: string;
  is_verified_provider: boolean;
  verified_rating: number | null;
  verified_review_count: number;
  external_rating?: number | null;
  external_review_count?: number | null;
  popularity_weighted_score?: number | null;
  verified_reviews_preview: DoctorReviewPreview[];
  recommendation_score: number;
  score_breakdown: DoctorScoreBreakdown;
  xai_explanation: DoctorXAIExplanation;
}

export interface SyncSourceStatus {
  source: string;
  reachable: boolean;
  fetched: number;
  upserted: number;
  error: string | null;
}

export interface SyncRegistryResponse {
  geocoded_location: {
    latitude: number;
    longitude: number;
    city: string;
    state: string;
    country: string;
    display_name: string;
    provider: string;
  } | null;
  total_fetched: number;
  total_upserted: number;
  sources: SyncSourceStatus[];
}

export interface DoctorRecommendResponse {
  success: boolean;
  total_profiles_evaluated: number;
  returned_count: number;
  patient_context: {
    normalized_symptoms: string[];
    additional_terms: string[];
    preferred_specialization: string | null;
    max_fee: number | null;
    location: string | null;
    geocoded_location: SyncRegistryResponse['geocoded_location'];
    preferred_distance_km: number;
    missing_inputs: string[];
  };
  specialization_insights: SpecializationInsight[];
  report_analysis: ReportAnalysisResult | null;
  registry_sync: SyncRegistryResponse | null;
  recommendations: RecommendedDoctor[];
  clinical_disclaimer: string;
}

async function requestMultipart<T>(
  endpoint: string,
  formData: FormData,
  timeoutMs: number = 45000
): Promise<T> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      method: 'POST',
      body: formData,
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
      },
    });
    clearTimeout(timeoutId);

    if (!response.ok) {
      let errData: any;
      try {
        errData = await response.json();
      } catch {
        errData = { code: 'server_error', message: `Server returned HTTP ${response.status}` };
      }
      throw new ApiException({
        code: errData.code || 'request_failed',
        message: errData.message || 'Request failed. Please try again.',
        fields: errData.fields || {},
        status: response.status,
      });
    }
    return (await response.json()) as T;
  } catch (error: any) {
    clearTimeout(timeoutId);
    if (error instanceof ApiException) throw error;
    if (error.name === 'AbortError') {
      throw new ApiException({
        code: 'timeout',
        message: 'The request timed out. Please check your connection and try again.',
      });
    }
    throw new ApiException({
      code: 'network_error',
      message: error.message || 'Network error. Please verify the backend server is running.',
    });
  }
}

// ----------------- API Methods -----------------

export const api = {
  getHealth: () => request<{ status: string; service: string }>('/health/'),

  getSymptoms: () =>
    request<{ count: number; results: SymptomItem[] }>('/disease/symptoms/'),

  predictDisease: (symptoms: string[], signal?: AbortSignal) =>
    request<DiseasePredictionResult>(
      '/disease/predict/',
      {
        method: 'POST',
        body: JSON.stringify({ symptoms }),
        signal,
      },
      30000
    ),

  getDiseaseFollowUps: (payload: {
    symptoms: string[];
    age?: number | null;
    sex?: string;
    duration_days?: number | null;
    language?: 'en' | 'hi' | 'mr';
  }) =>
    request<{ questions: DiseaseFollowUpQuestion[] }>(
      '/disease/follow-ups/',
      {
        method: 'POST',
        body: JSON.stringify({ ...payload, language: payload.language || getActiveLanguage() }),
      },
      25000
    ),

  triageDisease: (payload: DiseaseTriagePayload & { language?: 'en' | 'hi' | 'mr' }, signal?: AbortSignal) =>
    request<DiseaseTriageResult>(
      '/disease/triage/',
      {
        method: 'POST',
        body: JSON.stringify({ ...payload, language: payload.language || getActiveLanguage() }),
        signal,
      },
      45000
    ),

  searchDisease: (query: string, signal?: AbortSignal, language?: 'en' | 'hi' | 'mr') =>
    request<{ query: string; count: number; results: DiseaseSearchItem[] }>(
      `/disease/search/?q=${encodeURIComponent(query)}&lang=${language || getActiveLanguage()}`,
      { signal },
      30000
    ),

  searchDrugs: (q: string = '', page: number = 1, pageSize: number = 20, signal?: AbortSignal) =>
    request<DrugPaginatedResult>(
      `/drugs/?q=${encodeURIComponent(q)}&page=${page}&page_size=${pageSize}`,
      { signal }
    ),

  recommendDrug: (medicine: string, signal?: AbortSignal) =>
    request<DrugRecommendationResult>(
      '/drugs/recommend/',
      {
        method: 'POST',
        body: JSON.stringify({ medicine }),
        signal,
      },
      30000
    ),

  getHeartOptions: (signal?: AbortSignal) =>
    request<HeartOptionsSchema>('/heart/options/', { signal }),

  assessHeartRisk: (data: Record<string, string>, signal?: AbortSignal) =>
    request<HeartAssessmentResult>(
      '/heart/assess/',
      {
        method: 'POST',
        body: JSON.stringify(data),
        signal,
      },
      30000
    ),

  sendChat: (query: string, messages?: ChatMessage[], signal?: AbortSignal) =>
    request<ChatResponse>(
      '/chat/',
      {
        method: 'POST',
        body: JSON.stringify({ query, messages, stream: false, language: getActiveLanguage() }),
        signal,
      },
      45000
    ),

  streamChat: async (
    query: string,
    onToken: (token: string) => void,
    onMeta?: (meta: { sources: string[] }) => void,
    onError?: (err: Error) => void,
    signal?: AbortSignal
  ) => {
    try {
      const response = await fetch(`${API_BASE_URL}/chat/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'text/event-stream',
        },
        body: JSON.stringify({ query, stream: true, language: getActiveLanguage() }),
        signal,
      });

      if (!response.ok) {
        throw new Error(`HTTP error ${response.status}`);
      }

      if (!response.body) {
        throw new Error('No readable stream available in response.');
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n\n');
        buffer = lines.pop() || '';

        for (const block of lines) {
          const blockLines = block.split('\n');
          let event = 'message';
          let data = '';

          for (const line of blockLines) {
            if (line.startsWith('event: ')) {
              event = line.replace('event: ', '').trim();
            } else if (line.startsWith('data: ')) {
              data = line.replace('data: ', '').trim();
            }
          }

          if (data) {
            try {
              const parsed = JSON.parse(data);
              if (event === 'meta' && onMeta) {
                onMeta(parsed);
              } else if (event === 'token' && parsed.token) {
                onToken(parsed.token);
              }
            } catch {
              // ignore malformed SSE
            }
          }
        }
      }
    } catch (err: any) {
      if (err.name !== 'AbortError') {
        if (onError) {
          onError(err);
        }
        throw err;
      }
    }
  },

  // ----------------- Doctor Recommendation Module -----------------

  getDoctorSpecializations: () =>
    request<{ count: number; google_places_configured?: boolean; results: SpecializationCatalogItem[] }>(
      '/doctors/specializations/'
    ),

  analyzeDoctorReport: (file: File | null, reportText: string = '') => {
    const fd = new FormData();
    if (file) fd.append('file', file);
    if (reportText.trim()) fd.append('report_text', reportText.trim());
    return requestMultipart<ReportAnalysisResult>('/doctors/analyze-report/', fd, 45000);
  },

  recommendDoctors: (payload: FormData | Record<string, any>) => {
    const lang = getActiveLanguage();
    if (payload instanceof FormData) {
      if (!payload.has('language')) payload.append('language', lang);
      return requestMultipart<DoctorRecommendResponse>('/doctors/recommend/', payload, 60000);
    }
    return request<DoctorRecommendResponse>(
      '/doctors/recommend/',
      {
        method: 'POST',
        body: JSON.stringify({ ...payload, language: payload.language || lang }),
      },
      60000
    );
  },

  syncDoctorRegistry: (payload: {
    location?: string;
    specialization?: string;
    latitude?: number | null;
    longitude?: number | null;
    radius_km?: number;
    source?: 'auto' | 'google_places' | 'npi' | 'osm' | 'both' | 'all';
    limit?: number;
  }) =>
    request<SyncRegistryResponse>(
      '/doctors/sync-registry/',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
      45000
    ),

  importDoctorsFile: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return requestMultipart<{ imported_doctors: number; imported_reviews: number; errors: string[] }>(
      '/doctors/import/',
      fd,
      30000
    );
  },

  createDoctorProfile: (payload: Record<string, any>) =>
    request<any>('/doctors/profiles/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getDoctorReviews: (doctorId: number, includePending: boolean = false) =>
    request<{
      doctor_id: number;
      doctor_name: string;
      verified_rating: number | null;
      verified_review_count: number;
      results: DoctorVerifiedReview[];
    }>(`/doctors/${doctorId}/reviews/?include_pending=${includePending}`),

  submitDoctorReview: (
    doctorId: number,
    payload: {
      reviewer_name: string;
      rating: number;
      review_text: string;
      verification_reference?: string;
    }
  ) =>
    request<DoctorVerifiedReview>(`/doctors/${doctorId}/reviews/`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
};
