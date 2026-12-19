import { CommonModule } from '@angular/common';
import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { UsageApiService } from './usage-api.service';
import { ServiceUsage, UsageDashboard, UsageSummary } from './usage.model';

@Component({
  selector: 'ops-root',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './app.component.html'
})
export class AppComponent implements OnInit {
  private readonly usageApi = inject(UsageApiService);

  dashboard: UsageDashboard | null = null;
  selectedService = 'all';
  loading = true;
  errorMessage = '';

  ngOnInit(): void {
    this.loadUsage();
  }

  get visibleServices(): ServiceUsage[] {
    if (!this.dashboard) return [];
    return this.selectedService === 'all'
      ? this.dashboard.services
      : this.dashboard.services.filter((service) => service.service === this.selectedService);
  }

  get selectedMetrics(): UsageSummary | null {
    if (!this.dashboard) return null;
    if (this.selectedService === 'all') return this.dashboard.summary;
    return this.dashboard.services.find((service) => service.service === this.selectedService) ?? null;
  }

  get worseningServices(): ServiceUsage[] {
    return this.dashboard?.services.filter((service) => service.trend.worsening) ?? [];
  }

  get dateRange(): string {
    if (!this.dashboard?.records.length) return 'No dates available';
    const dates = this.dashboard.records
      .map((record) => record.date)
      .filter((date): date is string => date !== null)
      .sort();
    if (!dates.length) return 'No dates available';
    return `${this.formatDate(dates[0])} - ${this.formatDate(dates[dates.length - 1])}`;
  }

  loadUsage(): void {
    this.loading = true;
    this.errorMessage = '';
    this.usageApi.getUsage().subscribe({
      next: (dashboard) => {
        this.dashboard = dashboard;
        this.loading = false;
      },
      error: () => {
        this.errorMessage = 'Usage data could not be loaded. Check that the API is running, then retry.';
        this.loading = false;
      }
    });
  }

  formatDate(value: string): string {
    return new Intl.DateTimeFormat('en', { month: 'short', day: 'numeric' })
      .format(new Date(`${value}T00:00:00`));
  }
}