#property strict
#property version "1.00"
#define BTC_COUNCIL_DEMO
input bool AllowDemo=false;
const bool UseFixed006=true;

bool SelectedAccount(long mode,long login,string server)
{
   return AllowDemo && mode==ACCOUNT_TRADE_MODE_DEMO && _Symbol=="BTCUSD";
}

int CouncilSide(datetime bar,double bid)
{
   if(MQLInfoInteger(MQL_TESTER) || AccountInfoInteger(ACCOUNT_TRADE_MODE)!=ACCOUNT_TRADE_MODE_DEMO)
      return 0;
   int f=FileOpen("BtcCouncilDemo.txt",FILE_READ|FILE_ANSI|FILE_TXT);
   if(f==INVALID_HANDLE) return 0;
   string row=FileReadString(f);
   bool complete=(FileTell(f)==FileSize(f));
   FileClose(f);
   string fields[];
   if(!complete || StringSplit(row,';',fields)!=8 || fields[0]!="V1" ||
      fields[1]!=IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN)) ||
      fields[2]!=AccountInfoString(ACCOUNT_SERVER) || fields[3]!=_Symbol ||
      fields[4]!=IntegerToString((long)bar)) return 0;
   long stamp=StringToInteger(fields[5]);
   long now=(long)TimeGMT();
   double ref=StringToDouble(fields[7]);
   if(IntegerToString(stamp)!=fields[5] || stamp<(long)bar || now<stamp ||
      now-stamp>10 || now>=(long)bar+60 || !MathIsValidNumber(ref) ||
      ref<=0 || MathAbs(bid-ref)>0.001*ref) return 0;
   return fields[6]=="BUY"?1:(fields[6]=="SELL"?-1:0);
}
#include "BtcAdaptiveCore.mqh"
