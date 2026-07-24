export interface JobCreateRequest {
  title: string;
  description: string;
}

export interface JobCreateResponse {
  job_id: number;
  job_title: string;
  message: string;
}
