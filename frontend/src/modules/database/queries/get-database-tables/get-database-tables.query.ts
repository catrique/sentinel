import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseTables } from './get-database-tables.model';

export class GetDatabaseTablesQuery implements IQuery<DatabaseTables> {
  constructor(
    private readonly schema = '',
    private readonly limit = 20,
  ) {}

  execute(handler: QueriesHandlerService): Observable<DatabaseTables> {
    const parameters = new URLSearchParams({ limit: String(this.limit) });
    if (this.schema) parameters.set('schema', this.schema);
    return handler.http.get<DatabaseTables>(`/database/tables?${parameters}`);
  }
}
