#include <Trade/Trade.mqh>
input double RiskPercent=0.10;
input ulong Magic=77053129;
CTrade trader;
datetime evaluated=0;
long initial_login=0;
string initial_server="";
datetime closeAttempt=0;

bool permitted()
{
   if(MQLInfoInteger(MQL_TESTER)) return true;
   ResetLastError();
   long mode=AccountInfoInteger(ACCOUNT_TRADE_MODE);
   if(GetLastError()!=0) return false;
   string server=AccountInfoString(ACCOUNT_SERVER);
   StringToLower(server);
   return SelectedAccount(mode,initial_login,initial_server)
      && AccountInfoInteger(ACCOUNT_MARGIN_MODE)==ACCOUNT_MARGIN_MODE_RETAIL_HEDGING
      && initial_login>0
      && AccountInfoInteger(ACCOUNT_LOGIN)==initial_login
      && AccountInfoString(ACCOUNT_SERVER)==initial_server
      && StringFind(server,"exness")>=0 && TerminalInfoInteger(TERMINAL_CONNECTED);
}

int OnInit()
{
   initial_login=AccountInfoInteger(ACCOUNT_LOGIN);
   initial_server=AccountInfoString(ACCOUNT_SERVER);
   if(!permitted() || Magic==0 || RiskPercent<=0 || RiskPercent>0.25 ||
      StringFind(_Symbol,"BTCUSD")!=0 || SymbolInfoString(_Symbol,SYMBOL_CURRENCY_BASE)!="BTC" ||
      SymbolInfoString(_Symbol,SYMBOL_CURRENCY_PROFIT)!="USD")
      return INIT_FAILED;
   trader.SetExpertMagicNumber(Magic);
   trader.SetAsyncMode(false);
   if(!trader.SetTypeFillingBySymbol(_Symbol)) return INIT_FAILED;
   evaluated=iTime(_Symbol,PERIOD_M5,0); // skip current bar after a restart
   return INIT_SUCCEEDED;
}

bool occupied(datetime now)
{
   bool active=false;
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong id=PositionGetTicket(i);
      if(!id) return true;
      if(PositionGetString(POSITION_SYMBOL)!=_Symbol) continue;
      active=true;
      if((ulong)PositionGetInteger(POSITION_MAGIC)!=Magic) continue;
      string label=PositionGetString(POSITION_COMMENT);
      int duration=label=="btc_6"?6:(label=="btc_36"?36:(label=="btc_576"?576:0));
      datetime opened=(datetime)PositionGetInteger(POSITION_TIME);
      if(duration>0 && now>=opened-opened%300+duration*300 && now-closeAttempt>=30 && permitted())
      {
         closeAttempt=now;
         bool ok=trader.PositionClose(id);
         Print("Timed exit ",ok," ",trader.ResultRetcodeDescription());
      }
   }
   for(int i=OrdersTotal()-1;i>=0;i--)
      if(!OrderGetTicket(i) || OrderGetString(ORDER_SYMBOL)==_Symbol) return true;
   return active;
}

bool entry_count_ok(datetime now)
{
   datetime day=now-now%86400;
   if(!HistorySelect(day,now)) return false;
   int entries=0;
   for(int i=HistoryDealsTotal()-1;i>=0;i--)
   {
      ulong id=HistoryDealGetTicket(i);
      if(id==0) return false;
      if(HistoryDealGetString(id,DEAL_SYMBOL)!=_Symbol ||
         (ulong)HistoryDealGetInteger(id,DEAL_MAGIC)!=Magic) continue;
      if(HistoryDealGetInteger(id,DEAL_ENTRY)==DEAL_ENTRY_IN) entries++;
   }
   return entries<6;
}

void OnTick()
{
   MqlTick tick;
   if(!permitted() || !SymbolInfoTick(_Symbol,tick) || tick.bid<=0 || tick.ask<=tick.bid) return;
   if(!MQLInfoInteger(MQL_TESTER) &&
      (!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) || !MQLInfoInteger(MQL_TRADE_ALLOWED) ||
       !AccountInfoInteger(ACCOUNT_TRADE_ALLOWED) || !AccountInfoInteger(ACCOUNT_TRADE_EXPERT))) return;
   bool busy=occupied(tick.time);
   datetime bar=iTime(_Symbol,PERIOD_M5,0);
   if(bar<=evaluated) return;
#ifdef BTC_COUNCIL_DEMO
   if(busy || tick.time>=bar+60) { evaluated=bar; return; }
   int consensus=CouncilSide(bar,tick.bid);
   if(consensus==0) return;
#endif
   evaluated=bar;
   if(busy || tick.time<bar || tick.time>=bar+60 || !entry_count_ok(tick.time)) return;
   MqlRates rates[];
   ArraySetAsSeries(rates,true);
   if(CopyRates(_Symbol,PERIOD_M5,1,289,rates)!=289) return;
   for(int i=0;i<289;i++)
      if(rates[i].time!=bar-(i+1)*300 || rates[i].low<=0 || rates[i].high<rates[i].low) return;
   double avg=0;
   for(int i=0;i<24;i++) avg+=rates[i].high-rates[i].low;
   avg/=24;
   double ref=rates[0].close;
   if(avg<=0 || rates[0].high-rates[0].low>3*avg || rates[0].spread<=0 ||
      rates[0].spread*_Point>0.15*avg || tick.ask-tick.bid>0.15*avg ||
      MathAbs(tick.bid-ref)>0.5*avg) return;
   int lengths[3]={288,48,12}, holds[3]={576,36,6};
   double gates[3]={0.22,0.32,0.48}, stops[3]={4.0,2.0,1.3}, rr[3]={2.2,1.8,1.4};
   for(int j=0;j<3;j++)
   {
      double top=rates[1].high,bottom=rates[1].low,path=0;
      for(int i=1;i<=lengths[j];i++)
      {
         top=MathMax(top,rates[i].high);
         bottom=MathMin(bottom,rates[i].low);
         path+=MathAbs(rates[i].close-rates[i-1].close);
      }
      int dir=ref>top?1:(ref<bottom?-1:0);
      if(!dir || path<=0 || MathAbs(ref-rates[lengths[j]].close)/path<gates[j]) continue;
#ifdef BTC_COUNCIL_DEMO
      if(dir!=consensus) { Print("Council veto: breakout disagreement"); return; }
#endif
      double unit=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
      double step=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP);
      double minimum=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN);
      if(unit<=0 || step<=0 || minimum<=0) return;
      double price=dir==1?tick.ask:tick.bid;
      double sl=NormalizeDouble(MathRound((price-dir*stops[j]*avg)/unit)*unit,_Digits);
      double tp=NormalizeDouble(MathRound((price+dir*stops[j]*avg*rr[j])/unit)*unit,_Digits);
      double gap=SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL)*_Point+tick.ask-tick.bid;
      if(sl<=0 || tp<=0 || (price-sl)*dir<=gap || (tp-price)*dir<=gap) return;
      ENUM_ORDER_TYPE action=dir==1?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
      double loss=0,margin=0;
      if(!OrderCalcProfit(action,_Symbol,minimum,price,sl,loss) || loss>=0) return;
      double budget=AccountInfoDouble(ACCOUNT_EQUITY)*RiskPercent/100.0;
      double cap=MathMin(SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX),budget*minimum/(-loss));
      double volume=NormalizeDouble(MathFloor(cap/step)*step,8);
      if(UseFixed006)
      {
         volume=0.06;
         if(volume>SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX) ||
            MathAbs(volume-MathRound(volume/step)*step)>1e-9) return;
         double fixedLoss=0;
         if(!OrderCalcProfit(action,_Symbol,volume,price,sl,fixedLoss) ||
            fixedLoss>=0 || -fixedLoss>budget) return;
      }
      if(volume<minimum || !OrderCalcMargin(action,_Symbol,volume,price,margin) ||
         margin<=0 || margin>AccountInfoDouble(ACCOUNT_MARGIN_FREE)*0.2) return;
      if(!permitted() || occupied(tick.time) || TimeCurrent()>=bar+60) return;
#ifdef BTC_COUNCIL_DEMO
      if(CouncilSide(bar,tick.bid)!=dir || TimeGMT()-tick.time>5 || TimeGMT()<tick.time) return;
      if(!MathIsValidNumber(budget) || budget<=0 || !MathIsValidNumber(margin)) return;
#endif
      string tag="btc_"+IntegerToString(holds[j]);
      bool ok=trader.PositionOpen(_Symbol,action,volume,price,sl,tp,tag);
      Print("BTC request ",ok," code ",trader.ResultRetcode()," ",trader.ResultRetcodeDescription(),
            " deal ",trader.ResultDeal()," volume ",trader.ResultVolume());
      return;
   }
}
