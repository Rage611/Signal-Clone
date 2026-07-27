export type WSEventType =
  | 'MESSAGE_NEW'
  | 'MESSAGE_STATUS'
  | 'TYPING_START'
  | 'TYPING_STOP'
  | 'PRESENCE_UPDATE';

export interface WSMessage<T = Record<string, unknown>> {
  type: WSEventType | string;
  payload: T;
  meta?: Record<string, unknown>;
}
