#property strict
#property script_show_inputs
// Read only. Run on the same terminal as feed.py. Never submits trade requests.
void ExportCalendar()
{
   if(!TerminalInfoInteger(TERMINAL_CONNECTED)) return;
   datetime server=TimeTradeServer();
   datetime utc=TimeGMT();
   long offset=(long)MathRound((double)(server-utc)/900.0)*900;
   if(MathAbs(server-utc-offset)>10 || MathAbs(offset)>14*3600) return;
   MqlCalendarValue values[];
   int n=CalendarValueHistory(values,server-86400,server+172800,"US","USD");
   if(n<=0) return;
   string body=StringFormat("{\"known\":%I64d,\"until\":%I64d,\"events\":[",(long)utc,(long)utc+3000);
   int added=0;
   for(int i=0;i<n;i++)
   {
      MqlCalendarEvent event;
      if(!CalendarEventById(values[i].event_id,event)) return;
      if(event.importance!=CALENDAR_IMPORTANCE_HIGH) continue;
      if(values[i].time<server-3610 || values[i].time>server+3010) continue;
      if(event.time_mode!=CALENDAR_TIMEMODE_DATETIME) return;
      if(added++>0) body+=",";
      body+=StringFormat("{\"at\":%I64d,\"type\":\"USD_HIGH\"}",(long)values[i].time-offset);
   }
   int h=FileOpen("XauCalendar.tmp",FILE_WRITE|FILE_TXT|FILE_ANSI);
   if(h==INVALID_HANDLE) return;
   uint written=FileWriteString(h,body+"]}");
   FileClose(h);
   if(written>0 && !FileMove("XauCalendar.tmp",0,"XauCalendar.json",FILE_REWRITE))
      Print("Calendar file unavailable: ",GetLastError());
}

void OnStart()
{
   while(!IsStopped())
   {
      ExportCalendar();
      Sleep(300000);
   }
}
