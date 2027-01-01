#property strict
// Attach to the regular XAUUSD chart. No trade functions.
string Number(long n)
{
   if(n==LONG_MIN) return "";
   return DoubleToString((double)n/1000000.0,6);
}

int ExportNews()
{
   if(!TerminalInfoInteger(TERMINAL_CONNECTED) || StringFind(_Symbol,"XAUUSD")!=0 ||
      StringFind(_Symbol,"247")>=0) return 10;
   datetime server=TimeTradeServer();
   datetime now=TimeGMT();
   long shift=(long)MathRound((double)(server-now)/900.0)*900;
   if(MathAbs(server-now-shift)>10 || MathAbs(shift)>50400) return 10;
   MqlCalendarValue rows[];
   int n=CalendarValueHistory(rows,server-1800,server+172800,"US","USD");
   if(n<=0) return 30;
   string body="";
   int delay=30;
   for(int i=0;i<n;i++)
   {
      MqlCalendarEvent e;
      if(!CalendarEventById(rows[i].event_id,e)) return 10;
      if(e.time_mode!=CALENDAR_TIMEMODE_DATETIME) continue;
      string code=e.event_code;
      if(code=="" || StringFind(code,";")>=0) continue;
      if(MathAbs(rows[i].time-server)<=1200) delay=5;
      body+=StringFormat("%I64d;%s;%s;%s;%s;%s;%d\n",(long)rows[i].time-shift,code,
         Number(rows[i].forecast_value),Number(rows[i].prev_value),
         Number(rows[i].actual_value),Number(rows[i].revised_prev_value),
         (int)(e.importance==CALENDAR_IMPORTANCE_HIGH));
   }
   MqlTick tick;
   if(!SymbolInfoTick(_Symbol,tick)) return 5;
   string header=StringFormat("%I64d;%s;%I64d;%.8f;%.8f\n",
       (long)TimeGMT(),_Symbol,(long)tick.time-shift,tick.bid,tick.ask);
   int f=FileOpen("XauNews.tmp",FILE_WRITE|FILE_TXT|FILE_ANSI);
   if(f==INVALID_HANDLE) return 5;
   uint size=FileWriteString(f,header+body);
   FileClose(f);
   if(size>0 && !FileMove("XauNews.tmp",0,"XauNews.txt",FILE_REWRITE))
      Print("XauNews write failed ",GetLastError());
   return delay;
}

void OnStart()
{
   while(!IsStopped()) Sleep(1000*ExportNews());
}
