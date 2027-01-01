#property strict
#property version "1.30"
input bool AllowDemo=false;
input bool UseFixed006=true;

bool SelectedAccount(long mode,long login,string server)
{
   return AllowDemo && mode==ACCOUNT_TRADE_MODE_DEMO;
}
#include "BtcAdaptiveCore.mqh"
