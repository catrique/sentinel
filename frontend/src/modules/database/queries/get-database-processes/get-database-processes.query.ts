import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseProcesses } from './get-database-processes.model';

export interface DatabaseProcessParameters {
  search?: string;
  user?: string;
  schema?: string;
  command?: string;
  state?: string;
  onlyRunning?: boolean;
  sort?: 'id' | 'user' | 'host' | 'database' | 'command' | 'running_seconds' | 'state';
  direction?: 'asc' | 'desc';
  page?: number;
  pageSize?: number;
}

export class GetDatabaseProcessesQuery implements IQuery<DatabaseProcesses> {
  constructor(private readonly parameters: DatabaseProcessParameters = {}) {}

  execute(handler: QueriesHandlerService): Observable<DatabaseProcesses> {
    const query = new URLSearchParams({
      sort: this.parameters.sort ?? 'running_seconds',
      direction: this.parameters.direction ?? 'desc',
      page: String(this.parameters.page ?? 1),
      page_size: String(this.parameters.pageSize ?? 25),
      only_running: String(this.parameters.onlyRunning ?? false),
    });
    for (const [key, value] of Object.entries({
      search: this.parameters.search, user: this.parameters.user,
      schema: this.parameters.schema, command: this.parameters.command,
      state: this.parameters.state,
    })) if (value) query.set(key, value);
    return handler.http.get<DatabaseProcesses>(`/database/processes?${query}`);
  }
}
