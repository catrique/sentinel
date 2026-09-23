import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseTableDetail } from './get-database-table-detail.model';

export class GetDatabaseTableDetailQuery implements IQuery<DatabaseTableDetail> {
  constructor(private readonly schema: string, private readonly table: string) {}

  execute(handler: QueriesHandlerService): Observable<DatabaseTableDetail> {
    return handler.http.get<DatabaseTableDetail>(
      `/database/tables/${encodeURIComponent(this.schema)}/${encodeURIComponent(this.table)}`,
    );
  }
}
