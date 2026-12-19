import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { UsageDashboard } from './usage.model';

@Injectable({ providedIn: 'root' })
export class UsageApiService {
  private readonly http = inject(HttpClient);

  getUsage(): Observable<UsageDashboard> {
    return this.http.get<UsageDashboard>('/api/usage');
  }
}