import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseTables } from './get-database-tables.model';

export interface DatabaseTableParameters {
  schema?: string;
  search?: string;
  engine?: string;
  minimumBytes?: number;
  sort?: 'schema' | 'table' | 'engine' | 'rows_estimate' | 'data_bytes' | 'index_bytes' | 'total_bytes' | 'data_free_bytes';
  direction?: 'asc' | 'desc';
  page?: number;
  pageSize?: number;
}

export class GetDatabaseTablesQuery implements IQuery<DatabaseTables> {
  constructor(
    private readonly parameters: DatabaseTableParameters = {},
  ) {}

  execute(handler: QueriesHandlerService): Observable<DatabaseTables> {
    const query = new URLSearchParams({
      sort: this.parameters.sort ?? 'total_bytes',
      direction: this.parameters.direction ?? 'desc',
      page: String(this.parameters.page ?? 1),
      page_size: String(this.parameters.pageSize ?? 25),
    });
    if (this.parameters.schema) query.set('schema', this.parameters.schema);
    if (this.parameters.search) query.set('search', this.parameters.search);
    if (this.parameters.engine) query.set('engine', this.parameters.engine);
    if (this.parameters.minimumBytes) query.set('minimum_bytes', String(this.parameters.minimumBytes));
    return handler.http.get<DatabaseTables>(`/database/tables?${query}`);
  }
}
