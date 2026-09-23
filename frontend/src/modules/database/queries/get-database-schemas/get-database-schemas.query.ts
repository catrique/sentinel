import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseSchemas } from './get-database-schemas.model';

export interface DatabaseSchemaParameters {
  search?: string;
  sort?: 'schema' | 'tables' | 'data_bytes' | 'index_bytes' | 'total_bytes' | 'data_free_bytes';
  direction?: 'asc' | 'desc';
  page?: number;
  pageSize?: number;
}

export class GetDatabaseSchemasQuery implements IQuery<DatabaseSchemas> {
  constructor(private readonly parameters: DatabaseSchemaParameters = {}) {}

  execute(handler: QueriesHandlerService): Observable<DatabaseSchemas> {
    const query = new URLSearchParams({
      sort: this.parameters.sort ?? 'total_bytes',
      direction: this.parameters.direction ?? 'desc',
      page: String(this.parameters.page ?? 1),
      page_size: String(this.parameters.pageSize ?? 25),
    });
    if (this.parameters.search) query.set('search', this.parameters.search);
    return handler.http.get<DatabaseSchemas>(`/database/schemas?${query}`);
  }
}
