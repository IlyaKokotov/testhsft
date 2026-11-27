import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from './environments/environment';

export interface Repository {
    name: string;
    language: string | null;
    url: string;
}

export interface GithubUserResult {
    username: string;
    name: string | null;
    followers: number;
    repositories: Repository[];
    most_used_languages: string[];
    technologies: string[];
    avatar_url: string;
    profile_url: string;
    messages: {
        followers: string | null;
        repositories: string | null;
    };
}

@Injectable({
    providedIn: 'root'
})
export class GithubService {
    private readonly apiUrl = environment.apiUrl;

    constructor(private http: HttpClient) {}

    getUser(username: string): Observable<GithubUserResult> {
        const params = new HttpParams().set('username', username);
        return this.http.get<GithubUserResult>(this.apiUrl, { params });
    }
}
