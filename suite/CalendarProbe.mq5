#property strict
// Independent USD calendar health check. Never writes NewsWire or EA inputs.
void Probe()
{
   MqlCalendarValue events[];
   datetime start=TimeTradeServer();
   int n=-1, error=0, timed=0, unknown=0;
   if(TerminalInfoInteger(TERMINAL_CONNECTED) && start>0)
   {
      ResetLastError();
      n=CalendarValueHistory(events,start,start+172800,"US","USD");
      error=GetLastError();
      for(int i=0;i<n && error==0;i++)
      {
         MqlCalendarEvent meta;
         if(!CalendarEventById(events[i].event_id,meta)) {error=-2; break;}
         if(meta.time_mode==CALENDAR_TIMEMODE_DATETIME) timed++;
         else unknown++;
      }
   }
   else error=-1;
   string line=StringFormat("%I64d;%d;%d;%d;%d",(long)TimeGMT(),n,error,timed,unknown);
   int f=FileOpen("CouncilCalendar.tmp",FILE_WRITE|FILE_ANSI|FILE_TXT);
   if(f==INVALID_HANDLE) return;
   uint written=FileWriteString(f,line);
   FileClose(f);
   if(written==StringLen(line))
      FileMove("CouncilCalendar.tmp",0,"CouncilCalendar.txt",FILE_REWRITE);
}
void OnStart()
{
   while(!IsStopped()) { Probe(); Sleep(30000); }
}
