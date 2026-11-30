onClipEvent(enterFrame){
   if(_parent._parent._name == "p1bst")
   {
      gotoAndStop(_root.p1selt);
   }
   else if(_parent._parent._name == "p3bst")
   {
      gotoAndStop(_root.p3selt);
   }
   else
   {
      gotoAndStop(_root.p2selt);
   }
}
