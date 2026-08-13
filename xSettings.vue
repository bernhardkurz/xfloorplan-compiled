<!-- html section -->
<template lang="html">

   <!-- This is where the output from the Vue #app is displayed -->
    <b-container style="color: #c2c2c2;" >


    <!-- ****************** PAGE HEADER ****************** -->
    <template>
        <div id="settings" style="position:absolute; left: 100px; width: 1720px; top:66px;">

            <!-- ****************** RELOAD PAGE / BACK BUTTONS ****************** -->
            <div style="position:absolute; width:150px;  left:1550px; top:12px;" > <button style="color:grey; font-size:80% !important;" v-on:click="reloadPage()"> Reload Page </button></div>
            <div style="position:absolute; width:150px;  left:1550px; top:42px;" > <button style="color:grey; font-size:80% !important;" v-on:click="goToFloorplan()"> Floorplan </button></div>

            <div style="position:absolute; left:0px; top:0px; font-size: 160%; color: white;">Settings</div>

        </div>
    </template>



    <!-- ****************** USER INTERFACE - UI TIMERS ****************** -->
    <!-- ****************** USER INTERFACE - UI TIMERS ****************** -->
    <template id = "ui timers" >
        <div class="input-card" style="position:absolute; width:310px; height:280px; left:310px;  top:160px; ">
            <div class="card-body"
                style="position:absolute; width:260px; left:100px;  top:-5px; font-size: 110%; color: white;">UI Timers

                <div style="position:absolute; width:250px; left:-75px; top:55px;"><label>Single Circuit Lock (ms):</label></div>
                <b-form-input style="position:absolute; width:250px; left:-76px; top:85px;" v-model="settings.lighting_disable_timer_single" type="number" min="0" max="10000" step="100"></b-form-input>

                <div style="position:absolute; width:250px; left:-75px; top:130px;"><label>Group / Scene Lock (ms):</label></div>
                <b-form-input style="position:absolute; width:250px; left:-76px; top:160px;" v-model="settings.lighting_disable_timer_group" type="number" min="0" max="10000" step="100"></b-form-input>

            </div>
        </div>
    </template>



    <!-- ****************** USER INTERFACE - DISPLAY SETTINGS ****************** -->
    <!-- ****************** USER INTERFACE - DISPLAY SETTINGS ****************** -->
    <template id = "display settings" >
        <div class="input-card" style="position:absolute; width:310px; height:280px; left:650px;  top:160px; ">
            <div class="card-body"
                style="position:absolute; width:260px; left:100px;  top:-5px; font-size: 110%; color: white;">Display

                <div style="position:absolute; width:250px; left:-75px; top:55px;"><label>Number Animation (ms):</label></div>
                <b-form-input style="position:absolute; width:250px; left:-76px; top:85px;" v-model="settings.duration" type="number" min="0" max="5000" step="100"></b-form-input>

                <div style="position:absolute; width:250px; left:-75px; top:135px;">
                    <b-form-checkbox v-model="settings.show_brightness_values"> Show brightness values </b-form-checkbox>
                </div>

            </div>
        </div>
    </template>



    <!-- ****************** USER INTERFACE - COLOUR SETTINGS ****************** -->
    <!-- ****************** USER INTERFACE - COLOUR SETTINGS ****************** -->
    <template id = "colour settings" >
        <div class="input-card" style="position:absolute; width:310px; height:280px; left:990px;  top:160px; ">
            <div class="card-body"
                style="position:absolute; width:260px; left:100px;  top:-5px; font-size: 110%; color: white;">Colours

                <div style="position:absolute; width:150px; left:-75px; top:55px;"><label>LED On:</label></div>
                <b-form-input style="position:absolute; width:60px; left:100px; top:50px;" v-model="settings.led_on_colour" type="color"></b-form-input>

                <div style="position:absolute; width:150px; left:-75px; top:105px;"><label>LED Off:</label></div>
                <b-form-input style="position:absolute; width:60px; left:100px; top:100px;" v-model="settings.led_off_colour" type="color"></b-form-input>

            </div>
        </div>
    </template>



    <!-- ****************** USER INTERFACE - SAVE / RESET ****************** -->
    <!-- ****************** USER INTERFACE - SAVE / RESET ****************** -->
    <template id = "save and reset" >
        <div class="input-card" style="position:absolute; width:310px; height:120px; left:310px;  top:470px; ">
            <div class="card-body" style="position:absolute; width:260px; left:25px; top:20px;">
                <button :style="{color: settings_disable_save? 'grey' : 'white'}" :disabled="settings_disable_save" v-on:click="saveSettings()"> Save Settings </button>
                <button style="color:grey; margin-left:20px;" v-on:click="resetDefaults()"> Reset Defaults </button>
                <div style="position:absolute; width:250px; left:0px; top:45px; color: #7ec97e;" v-if="settings_saved">Settings saved</div>
            </div>
        </div>
    </template>

    </b-container>

</template>




<script>

export default {
  name: "Settings",


    data() {
      return {

        settings_saved: false,                        //show a short confirmation after a save
        settings_disable_save: false,                 //disable inputs for set time to allow home automation to process the request
        settings_disable_timer: 1500,

        //defaults mirror the hard-coded values in xFloorplan.vue
        settings: {
            lighting_disable_timer_single: 1500,      //input lock after single circuit commands (ms)
            lighting_disable_timer_group:  3500,      //input lock after group/scene commands (ms)
            duration:                      1000,      //animated-number animation duration (ms)
            show_brightness_values:        true,      //show the brightness number next to each light
            led_on_colour:                 "#ffa500", //spot light colour when on (non rgbw)
            led_off_colour:                "#636363", //spot light colour when off
        },

      };

    }, // --- End of data --- //




    methods: {


    // -- Store the current settings in the browser and (if available) sync them to Node-RED
    saveSettings: function() {
        //primary store - works standalone without any backend
        localStorage.setItem("fp_settings", JSON.stringify(this.settings));

        //optional sync to Node-RED via uibuilder, only if the app runs with one
        if (typeof uibuilder !== "undefined") {
            try {
                uibuilder.send({
                    'topic':    "settings_save",
                    'payload':  this.settings,
                    'page':     "xSettings",
                });
            } catch (e) { /* no uibuilder connection - localStorage is the store */ }
        }

        //disable the save button for set time whilst request is processed
        this.settings_disable_save = true
        setTimeout(() => {
            this.settings_disable_save = false
        }, this.settings_disable_timer);

        //show a short confirmation
        this.settings_saved = true
        setTimeout(() => {
            this.settings_saved = false
        }, 3000);
    },



    // -- Restore the hard-coded defaults (local only - press save to store them)
    resetDefaults: function() {
        this.settings = {
            lighting_disable_timer_single: 1500,
            lighting_disable_timer_group:  3500,
            duration:                      1000,
            show_brightness_values:        true,
            led_on_colour:                 "#ffa500",
            led_off_colour:                "#636363",
        };
    },



    //Navigate back to the floorplan page
    goToFloorplan(){
    this.$router.push('/xFloorplan')
      },



    //Refresh entire settings page
    reloadPage(){
    window.location.reload()
      },


    }, // --- End of methods --- //




    // Start-up
    mounted() {


        // load stored settings from the browser - primary store, no backend needed
        var stored = localStorage.getItem("fp_settings");
        if (stored !== null) {
            try { this.settings = Object.assign({}, this.settings, JSON.parse(stored)); }
            catch (e) { /* ignore corrupt entry, defaults stay active */ }
        }

        // optional Node-RED sync via uibuilder, only if the app runs with one
        if (typeof uibuilder !== "undefined") {
            try {
                uibuilder.start('/home', '/uibuilder/vendor/socket.io')

                // msg is updated when a standard msg is received from Node-RED
                uibuilder.onChange('msg', (msg) => {
                if (msg.page == "xSettings" && this.$route.path == "/settings") {                       //only run code if correct message type has been received

                  if (msg.fp_settings          != undefined)  {this.settings = Object.assign({}, this.settings, msg.fp_settings)}

                }});

                // request the stored settings from Node-RED
                uibuilder.send({
                    'cacheControl': "REPLAY",
                    'page':         "xSettings",
                });
            } catch (e) { /* no uibuilder available - localStorage is the store */ }
        }

    }, // --- End of mounted hook --- //

}// -- End of Export -- //

</script>




<style lang="scss" scoped>

[v-cloak]::before { content: "loading…" }


@import url(https://fonts.googleapis.com/css?family=Barlow);


label {
  font-size: 90%;
}


/*****************ALL THE INPUT CARDS*****/
.input-card{
  background-color: var(--card-background-colour);
  box-shadow: 0 5px 12px 0 var(--box-shadow);
  border-radius:.15rem!important;
}

</style>
