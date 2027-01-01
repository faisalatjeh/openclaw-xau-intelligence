#property strict
// Attach to the regular XAUUSD chart. No trade functions.
string Number(long n)
{
   if(n==LONG_MIN) return "";
   return DoubleToString((double)n/1000000.0,6);
}

// The first observation time is the current export, never a historical publication time.
string LaborContext(datetime server,long shift)
{
   static datetime refreshed=0;
   static string cached="";
   if(server>=refreshed && server-refreshed<600) return cached;
   MqlCalendarValue past[];
   int count=CalendarValueHistory(past,server-115*86400,server-1801,"US","USD");
   if(count<=0) return "";
   string data="";
   for(int j=0;j<count;j++)
   {
      MqlCalendarEvent meta;
      if(!CalendarEventById(past[j].event_id,meta)) continue;
      string c=meta.event_code;
      bool core=(c=="core-cpi-mm" || c=="consumer-price-index-ex-food-energy-mm");
      if(!core && past[j].time<server-45*86400) continue;
      if(!core && c!="ppi-mm" && c!="producer-price-index-mm" &&
         c!="average-hourly-earnings-mm" && c!="adp-nonfarm-employment-change" && c!="initial-jobless-claims" &&
         c!="jolts-job-openings" && c!="ism-manufacturing-employment" &&
         c!="ism-non-manufacturing-employment") continue;
      if(past[j].actual_value==LONG_MIN || meta.time_mode!=CALENDAR_TIMEMODE_DATETIME) continue;
      data+=StringFormat("%I64d;%s;;%s;%s;;H\n",(long)past[j].time-shift,c,
         Number(past[j].prev_value),Number(past[j].actual_value));
   }
   refreshed=server;
   cached=data;
   return cached;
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
   body+=LaborContext(server,shift);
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
