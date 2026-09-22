import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseTimeseries } from './get-database-timeseries.model';

export class GetDatabaseTimeseriesQuery implements IQuery<DatabaseTimeseries> {
  execute(handler: QueriesHandlerService): Observable<DatabaseTimeseries> {
    return handler.http.get<DatabaseTimeseries>('/database/timeseries');
  }
}
