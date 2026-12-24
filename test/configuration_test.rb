require "kamal"
require "kamal/cli/main"
require "minitest/autorun"
require "tmpdir"

class ConfigurationTest < Minitest::Test
  def test_native_glitchtip_mail_uses_patient_smtp
    original = ENV.to_h
    Dir.mktmpdir do |dir|
      op = File.join(dir, "op")
      File.write(op, <<~'SCRIPT')
        #!/usr/bin/env ruby
        require "json"
        exit if ARGV.first == "--version" || ARGV.first == "account"
        abort unless ARGV.take(3) == %w[item get hubcap]
        fields = ARGV.join(" ").scan(/label=(\w+)/).flatten
        puts JSON.generate(fields.map { |key| {reference: "op://Stryker/hubcap/#{key}", value: "test-#{key}"} })
      SCRIPT
      File.chmod(0o700, op)
      ENV["PATH"] = "#{dir}:#{ENV.fetch("PATH")}"
      ENV["MAILGUN_SMTP_LOGIN"] = "test@example.org"
      ENV["MAILGUN_SMTP_PASSWORD"] = "test-password"

      config = Kamal::Configuration.create_from(config_file: Pathname("config/deploy.yml"))
      services = config.accessories.to_h { |accessory| [accessory.name, accessory] }
      refute services.key?("patients-mail")
      errors = services.fetch("patients-errors")
      assert_nil errors.port
      assert_includes errors.option_args.join(" "), "--env-file"
      assert_includes errors.option_args.join(" "), "/root/.kamal/apps/hubcap/env/patients-discord.env"
      refute errors.env.to_h.key?("EMAIL_HOST_PASSWORD")
      %w[glitchtip-worker glitchtip-web].each do |name|
        service = services.fetch(name)
        assert_equal service.image, errors.image
        env = service.env.to_h
        assert_equal "smtp.mailgun.org", env.fetch("EMAIL_HOST")
        assert_equal "587", env.fetch("EMAIL_PORT")
        assert_equal "true", env.fetch("EMAIL_USE_TLS")
        assert_equal "test@example.org", env.fetch("EMAIL_HOST_USER")
        assert_equal "test-password", env.fetch("EMAIL_HOST_PASSWORD")
        refute env.key?("EMAIL_URL")
        refute env.key?("UPTIME_EMAIL")
      end
    end
  ensure
    ENV.replace(original)
  end
end
