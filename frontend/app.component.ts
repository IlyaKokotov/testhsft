import { Component, OnDestroy } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { finalize, Subscription } from 'rxjs';
import { GithubService, GithubUserResult } from './github.service';
import { environment } from './environments/environment';

@Component({
    selector: 'app-root',
    standalone: false,
    templateUrl: './app.component.html',
    styleUrl: './app.component.css'
})
export class AppComponent implements OnDestroy {

    readonly usernameRulesMessage = 'Use 1–39 Latin letters, numbers, or single hyphens. A hyphen cannot be first or last.';
    githubUsername = '';
    data: GithubUserResult | null = null;
    error = '';
    loading = false;
    visibleRepositoryCount = 100;
    private activeSearch: Subscription | null = null;
    private readonly githubUsernamePattern = /^(?!.*--)[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$/;
    private searchGeneration = 0;

    constructor(private githubService: GithubService) {}

    isUsernameEmpty(): boolean {
        return !this.githubUsername.trim();
    }

    isUsernameInvalid(): boolean {
        const username = this.githubUsername.trim();
        return !username || !this.githubUsernamePattern.test(username);
    }

    search(): void {
        const username = this.githubUsername.trim();
        this.cancelActiveSearch();
        if (!username) {
            this.error = 'Enter a GitHub username.';
            this.data = null;
            this.loading = false;
            return;
        }
        if (!this.githubUsernamePattern.test(username)) {
            this.error = this.usernameRulesMessage;
            this.data = null;
            this.loading = false;
            return;
        }

        const generation = this.searchGeneration;
        this.loading = true;
        this.error = '';
        this.data = null;
        this.visibleRepositoryCount = 100;
        const startedAt = performance.now();

        this.activeSearch = this.githubService.getUser(username).pipe(
            finalize(() => {
                if (generation === this.searchGeneration) {
                    this.loading = false;
                }
            })
        ).subscribe({
            next: (data) => {
                if (generation !== this.searchGeneration) {
                    return;
                }
                this.data = data;
                if (environment.debug) {
                    console.debug(
                        `[GitHub Analyzer] Search completed in ${(performance.now() - startedAt).toFixed(1)} ms`
                    );
                }
            },
            error: (error: HttpErrorResponse) => {
                if (generation !== this.searchGeneration) {
                    return;
                }
                this.error = typeof error.error?.detail === 'string'
                    ? error.error.detail
                    : 'Could not load this GitHub user.';
                if (environment.debug) {
                    console.debug(
                        `[GitHub Analyzer] Search failed in ${(performance.now() - startedAt).toFixed(1)} ms`
                    );
                }
            }
        });
    }

    showMoreRepositories(): void {
        this.visibleRepositoryCount += 100;
    }

    ngOnDestroy(): void {
        this.cancelActiveSearch();
    }

    private cancelActiveSearch(): void {
        this.searchGeneration += 1;
        this.activeSearch?.unsubscribe();
        this.activeSearch = null;
    }
}
