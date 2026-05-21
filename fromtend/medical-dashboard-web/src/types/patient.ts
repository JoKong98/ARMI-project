export interface PatientItem {
  patientId: number;
  name: string;
  age: number;
  sex: 'MALE' | 'FEMALE';
  patientStatus: 'ADMITTED';
  bedStationId: number | null;
  roomCode: string | null;
  bedNumber: string | null;
}

export interface PatientListResponse {
  patients: PatientItem[];
}
